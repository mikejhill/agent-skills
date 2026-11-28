---
name: Task Temp Files
description: Where agents put temporary files that serve only the current task, such as generated scripts, command output, and intermediate analyses.
applyTo: "**"
---

# Task Temp Files

Put files that only serve the current task in a task folder under the OS temp directory: scripts you generate to run, command and tool output, downloads to inspect, intermediate analyses, and read-only clones. The OS cleans this location on its own, so nothing here needs to outlive the task.

## Location

| OS | Task root |
| --- | --- |
| Windows | `%TEMP%\agent-skills\tasks\` |
| macOS | `$TMPDIR/agent-skills-<uid>/tasks/` |
| Linux | `${TMPDIR:-/tmp}/agent-skills-<uid>/tasks/` |

- One folder per task: `<task-root>/<YYYY-MM-DD>/<HHMMSS>-<harness>-<slug>/`, local time, for example `2026-11-28/154417-claude-pr-review/`. `<harness>` is the lowercase harness name (`claude`, `codex`, `copilot`); `<slug>` is two to four kebab-case words.
- Create the task folder exclusively, failing if it exists; on a clash add `-2`, `-3`. Reuse it for the rest of the task, and keep all of the task's temp files in it.
- On Unix, `<uid>` is `id -u`. Create `agent-skills-<uid>` with mode `0700`; before using it, verify it is a directory you own, not a symlink, and stop if not.
- Never use `$XDG_RUNTIME_DIR` (small, memory-backed, removed at logout), the home or profile folder, a project folder, or loose files directly in the temp directory.
- If a sandbox blocks the task root, use the temp directory the harness provides, and still create one task folder in it.

```powershell
$d = Join-Path $env:TEMP ('agent-skills\tasks\{0:yyyy-MM-dd}\{0:HHmmss}-claude-pr-review' -f (Get-Date))
New-Item -ItemType Directory -Path $d   # fails if it exists
```

```sh
r="${TMPDIR:-/tmp}/agent-skills-$(id -u)"; mkdir -p -m 700 "$r"
[ -d "$r" ] && [ ! -L "$r" ] && [ -O "$r" ] || exit 1
d="$r/tasks/$(date +%F/%H%M%S)-codex-pr-review"; mkdir -p "${d%/*}" && mkdir "$d"
```

## Lifetime

- Files here may vanish at any time after the task. Never keep the only copy of anything the user needs afterwards here: deliverables go to the project or to the user's location for generated content, and uncommitted work stays in a real checkout.
- No cleanup is required. Delete your own task folder if you like; never delete or sweep folders from other tasks.
- When the user may want to inspect something here, give its full path.
