"""Offline Codex rollout statistics (Python 3.9+)."""
import argparse
import json
import os
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path, PureWindowsPath

KEYS = ("input_tokens", "cached_input_tokens", "output_tokens",
        "reasoning_output_tokens", "total_tokens")


def usage(value):
    if not isinstance(value, dict) or any(
        type(value.get(k)) is not int or value[k] < 0 for k in KEYS
    ):
        return None
    return {k: value[k] for k in KEYS}


def metrics(rows):
    result = {k: sum(row[k] for row in rows) for k in KEYS}
    result["uncached_input_tokens"] = result["input_tokens"] - result["cached_input_tokens"]
    result["cache_hit_ratio"] = (result["cached_input_tokens"] / result["input_tokens"]
                                 if result["input_tokens"] else None)
    return result


def events(lines, warnings):
    for line in lines:
        try:
            event = json.loads(line)
            if not isinstance(event, dict) or not isinstance(event.get("payload"), dict):
                raise ValueError()
            yield event
        except (ValueError, UnicodeError):
            warnings.add("Malformed or unsupported event")


def index_titles(home):
    titles = {}
    path = home / "session_index.jsonl"
    if path.is_file():
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                    if isinstance(row.get("thread_name"), str) and row.get("id"):
                        titles[row["id"]] = row["thread_name"]
                except (ValueError, AttributeError):
                    continue
    return titles


def analyze(lines, filename, titles):
    warnings = set()
    meta = {}
    first = None
    previous = None
    totals = []
    peak = 0
    models, efforts, calls = set(), set(), set()
    limits = {}
    start = end = None
    count = 0
    for event in events(lines, warnings):
        p = event["payload"]
        kind, subtype = event.get("type"), p.get("type")
        stamp = event.get("timestamp")
        if isinstance(stamp, str):
            try:
                dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                if dt.tzinfo is not None:
                    start = min(start, dt) if start else dt
                    end = max(end, dt) if end else dt
            except ValueError:
                warnings.add("Invalid timestamp")
        if kind == "session_meta":
            meta.update(p)
        elif kind == "turn_context":
            if isinstance(p.get("model"), str):
                models.add(p["model"])
            if isinstance(p.get("effort"), str):
                efforts.add(p["effort"])
        elif kind == "response_item":
            if subtype in ("function_call", "custom_tool_call", "web_search_call"):
                calls.add(p.get("call_id") or p.get("id") or ("event", count))
            if subtype == "message" and p.get("role") == "user" and not first:
                for part in p.get("content", []):
                    if not isinstance(part, dict):
                        continue
                    message = part.get("text", "").strip()
                    if message and not message.startswith(("# AGENTS.md", "<environment_context>",
                                                            "<user_instructions>", "context: renderer=")):
                        first = " ".join(message.split())[:150]
                        break
        elif kind == "event_msg" and subtype == "user_message" and not first:
            if isinstance(p.get("message"), str):
                first = " ".join(p["message"].split())[:150]
        elif kind == "event_msg" and subtype == "token_count":
            info = p.get("info")
            if isinstance(info, dict):
                current = usage(info.get("total_token_usage"))
                last = usage(info.get("last_token_usage"))
                if current is None:
                    warnings.add("Unsupported cumulative token usage")
                elif current != previous:
                    if previous and any(current[k] < previous[k] for k in KEYS):
                        totals.append(previous)
                        warnings.add("Cumulative counter decreased; reset assumed")
                    previous = current
                    if last:
                        peak = max(peak, last["input_tokens"])
                    else:
                        warnings.add("Missing last token usage")
            for name in ("primary", "secondary"):
                rate = (p.get("rate_limits") or {}).get(name)
                if isinstance(rate, dict) and isinstance(rate.get("used_percent"), (int, float)):
                    sample = {k: rate.get(k) for k in ("used_percent", "window_minutes", "resets_at")}
                    limits.setdefault(name, {"first": sample})["last"] = sample
        count += 1
    if previous:
        totals.append(previous)
    else:
        warnings.add("No supported token counters")
    if not meta:
        warnings.add("Missing session metadata")
    sid = meta.get("id") or meta.get("session_id")
    parent = meta.get("parent_thread_id")
    source = meta.get("source")
    guardian = meta.get("thread_source") == "guardian_review" or (
        isinstance(source, dict) and source.get("subagent") == {"other": "guardian"})
    kind = "guardian" if guardian else ("other" if isinstance(source, dict) or not meta else "main")
    title, title_source = filename, "filename"
    for value, label in ((meta.get("title") or meta.get("thread_name"), "metadata"),
                         (titles.get(sid), "session_index"), (first, "first_user_message"),
                         (sid, "session_id")):
        if isinstance(value, str) and value.strip():
            title, title_source = value, label
            break
    tokens = metrics(totals)
    if tokens["uncached_input_tokens"] < 0 or tokens["reasoning_output_tokens"] > tokens["output_tokens"] or (
        tokens["total_tokens"] != tokens["input_tokens"] + tokens["output_tokens"]
    ):
        warnings.add("Inconsistent token counters")
    return {"id": sid, "parent_id": parent, "title": title, "title_source": title_source,
            "filename": filename, "project": PureWindowsPath(meta.get("cwd") or "").name or None,
            "kind": kind, "started_at": start.isoformat() if start else None,
            "ended_at": end.isoformat() if end else None,
            "duration_seconds": (end - start).total_seconds() if start and end else None,
            "models": sorted(models), "efforts": sorted(efforts), "tokens": tokens,
            "peak_request_input_tokens": peak, "tool_calls": len(calls),
            "rate_limits": limits, "warnings": sorted(warnings)}


def read_input(path, titles):
    if path.is_dir():
        for file in sorted(path.rglob("*.jsonl")):
            if file.name.startswith("rollout-"):
                yield from read_input(file, titles)
    elif path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                if not member.is_dir() and member.filename.endswith(".jsonl") and Path(member.filename).name.startswith("rollout-"):
                    with archive.open(member) as stream:
                        yield analyze(stream, Path(member.filename).name, titles)
    elif path.suffix.lower() == ".jsonl":
        with path.open("rb") as stream:
            yield analyze(stream, path.name, titles)
    else:
        raise ValueError("Expected JSONL, directory or ZIP")


def report(sessions, anonymize=False):
    unique = {}
    for row in sessions:
        key = row["id"] or row["filename"]
        old = unique.get(key)
        if old is None or (row["ended_at"] or "") > (old["ended_at"] or ""):
            unique[key] = row
    rows = list(unique.values())
    if not rows:
        raise ValueError("No session logs found")
    groups = {kind: metrics([r["tokens"] for r in rows if r["kind"] == kind])
              for kind in ("main", "guardian", "other")}
    total = metrics([r["tokens"] for r in rows])
    warnings = sorted({w for r in rows for w in r["warnings"]})
    warnings.append("Guardian totals cover supplied/discovered logs only")
    if anonymize:
        aliases = {r["id"]: "session-" + str(i + 1) for i, r in enumerate(rows) if r["id"]}
        for r in rows:
            r["id"] = aliases.get(r["id"])
            r["parent_id"] = aliases.get(r["parent_id"])
            for key in ("title", "title_source", "filename", "project", "started_at", "ended_at"):
                r.pop(key, None)
            r.pop("rate_limits", None)
    return {"schema_version": 1, "session_count": len(rows), "tokens": total,
            "by_kind": groups, "guardian_share": groups["guardian"]["total_tokens"] / total["total_tokens"]
            if total["total_tokens"] else None, "sessions": rows, "warnings": warnings}


def render_text(data):
    lines = []
    for row in data["sessions"]:
        lines.extend([f"Session: {row.get('title', row.get('id'))}",
                      f"Project: {row.get('project', '-')}",
                      f"Title source: {row.get('title_source', '-')}",
                      f"Log file: {row.get('filename', '-')}",
                      f"Kind: {row['kind']}; models: {', '.join(row['models'])}",
                      f"Duration seconds: {row['duration_seconds']}",
                      f"Tokens: {row['tokens']['total_tokens']:,}", ""])
    lines.append(f"Sessions: {data['session_count']}")
    for key, value in data["tokens"].items():
        lines.append(f"{key}: {value}")
    for kind, values in data["by_kind"].items():
        lines.append(f"{kind}: {values['total_tokens']:,} tokens")
    lines.append(f"Guardian share: {data['guardian_share']}")
    lines.extend("Warning: " + w for w in data["warnings"])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, nargs="+")
    source.add_argument("--latest", action="store_true")
    parser.add_argument("--codex-home", type=Path, default=Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")))
    parser.add_argument("--format", choices=("text", "json"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--anonymize", action="store_true")
    args = parser.parse_args()
    try:
        titles = index_titles(args.codex_home)
        if args.latest:
            rows = list(read_input(args.codex_home / "sessions", titles))
            mains = [r for r in rows if r["kind"] == "main"]
            if not mains:
                raise ValueError("No main session found")
            latest = max(mains, key=lambda r: r["ended_at"] or "")
            rows = [latest] + [r for r in rows if r["kind"] == "guardian" and latest["id"]
                               and r["parent_id"] == latest["id"]]
        else:
            rows = [r for path in args.input for r in read_input(path, titles)]
        data = report(rows, args.anonymize)
        fmt = args.format or ("json" if args.output and args.output.suffix.lower() == ".json" else "text")
        result = json.dumps(data, ensure_ascii=False, indent=2) if fmt == "json" else render_text(data)
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(result + "\n")
        else:
            print(result)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(2, f"Analysis failed: {exc}\n")


if __name__ == "__main__":
    main()
