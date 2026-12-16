# Codex usage analysis

Analyze Codex session logs, token usage, cache efficiency and Guardian overhead without consuming AI tokens.

## Requirements

Python 3.9+. No API keys, network access or third-party packages required.

Run the following commands from the skill directory.

## Usage examples

### Analyze the latest Codex session without AI

Automatically select the main session with the latest recorded event and its discovered direct Guardian children.

```powershell
python scripts/analyze.py --latest
```

Check the session title and filename: the latest session is not necessarily the current or intended session.

### Analyze a specific session

Analyze a known JSONL session log.

```powershell
python scripts/analyze.py --input session.jsonl
```

### Analyze multiple sessions

Calculate combined and individual session statistics. Include related Guardian logs for complete accounting.

```powershell
python scripts/analyze.py --input session1.jsonl session2.jsonl
```

### Analyze sessions from a directory

Recursively analyze rollout-*.jsonl files in the specified directory.

```powershell
python scripts/analyze.py --input "C:\logs\2026\12"
```

### Analyze archived session logs

Analyze rollout-*.jsonl logs directly from a ZIP archive without manual extraction.

```powershell
python scripts/analyze.py --input sessions.zip
```

### Generate a JSON report for further AI analysis

Save structured statistics for further interpretation in ChatGPT.

```powershell
python scripts/analyze.py --latest --format json --output report.json
```

### Generate an anonymized report for ChatGPT

Remove session titles, project names, filenames, timestamps and rate limit samples, and replace session IDs with aliases.

```powershell
python scripts/analyze.py --latest --anonymize --output report.json
```

JSON format is inferred from the .json output extension. Review the report before sharing.

### Use a custom Codex home directory

Override the default location used for session discovery and the local session index.

```powershell
python scripts/analyze.py --latest --codex-home "C:\codex-data"
```

### Display available CLI options

```powershell
python scripts/analyze.py --help
```

## CLI parameters

| Parameter | Description |
| --- | --- |
| `--input PATH [PATH ...]` | Analyze one or more JSONL files, directories or ZIP archives. Mutually exclusive with `--latest`. |
| `--latest` | Select the latest main session and discovered direct Guardian children. Mutually exclusive with `--input`. |
| `--format text` | Human-readable output. Default unless the output filename ends in .json. |
| `--format json` | Structured JSON output for further processing. |
| `--output PATH` | Save the report to a file instead of standard output. Existing files are never overwritten. |
| `--anonymize` | Remove identifying session metadata and alias session IDs. |
| `--codex-home PATH` | Override the Codex home directory. Defaults to CODEX_HOME or ~/.codex. |
| `--help` | Display CLI usage information. |

Specify either `--input` or `--latest`. Without `--output`, the report is printed to the terminal.

## AI integration

The utility supports three workflows:

- Codex: invoke the installed `$codex-usage-analysis` Skill.
- ChatGPT: provide session logs or a previously generated JSON report for interpretation.
- Independent CLI: run the script directly without an AI agent.

JSON reports include schema_version, aggregate token metrics, groups, individual sessions and warnings.

## Privacy and security

Default reports include session titles (possibly a prompt excerpt), project names, IDs and filenames. Use `--anonymize` when preparing reports for external analysis. Review the result before sharing; anonymization is not a guarantee against reidentification. Never upload confidential logs without authorization.

## Limitations

Guardian statistics cover only supplied or discovered logs. When analyzing explicit input, include related Guardian logs yourself. Automatic discovery searches CODEX_HOME/sessions (default ~/.codex/sessions). Directory and ZIP discovery selects rollout-*.jsonl files.

See [analysis methodology](references/methodology.md) for metric definitions, interpretation and limitations.

## Testing

Run the automated tests using the Python standard library:

```powershell
python -m unittest discover -s tests
```
