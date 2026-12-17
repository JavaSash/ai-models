# Cognitive efficiency skill

The canonical policy remains in `agents/standalone/cognitive-efficiency.md`. This skill is a lightweight adapter, not a copy.

Install from the repository root in PowerShell:

```powershell
.\agents\skills\install-skills.ps1 -Name cognitive-efficiency
```

The existing installer creates a symbolic link under `~/.agents/skills`. Keep the repository clone available and update it with git pull. Restart Codex if the new skill is not discovered.

Invoke explicitly with `$cognitive-efficiency` followed by the task. The policy is read on activation, not on every response. ChatGPT integration is a separate future step.
