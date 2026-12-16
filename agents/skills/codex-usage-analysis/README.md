# Codex usage analysis

Offline Python 3.9+ CLI; no API, network or third-party packages required.

Run from this directory:

```powershell
python scripts/analyze.py --input session.jsonl
python scripts/analyze.py --input "C:\logs\2026\12"
python scripts/analyze.py --input sessions.zip
python scripts/analyze.py --latest
python scripts/analyze.py --latest --format json --output report.json --anonymize
python -m unittest discover -s tests
```

--latest selects the main session with the latest recorded event under CODEX_HOME/sessions (default ~/.codex/sessions) and its discovered direct Guardian children. Verify identity: latest is not necessarily current. --codex-home overrides discovery and session index location. Explicit input accepts multiple paths; directory and ZIP discovery selects rollout-*.jsonl. Supply related Guardian logs for complete accounting. Output defaults to text, or JSON for a .json output filename. Existing output files are never overwritten.

Three modes: invoke the installed Skill in Codex, provide logs or a generated report to ChatGPT, or run the CLI independently. No agent is needed for quantitative analysis. JSON includes schema_version, aggregate tokens, groups, sessions and warnings. Default reports include session titles (possibly a prompt excerpt), project names, IDs and filenames; --anonymize removes those identifiers and timestamps and aliases IDs. Review before sharing; anonymization is not a guarantee against reidentification. Never upload confidential logs without authorization.

See references/methodology.md for interpretation and limitations.
