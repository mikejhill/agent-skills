---
name: Task Temp Files
description: Where agents put temporary files that serve only the current task, such as generated scripts, command output, and intermediate analyses.
applyTo: "**"
---

# Task Temp Files

Put files that serve only the current task (generated scripts, command output, intermediate analyses, read-only clones) in one task folder under the OS temp directory. The OS cleans it.

- Path: `<task-root>/<YYYY-MM-DD>/<HHMMSS>-<harness>-<slug>/`, local time, for example `2026-11-28/154417-claude-pr-review/`. Create it exclusively and reuse it for the whole task.
- Task root: Windows `%TEMP%\agent-skills\tasks\`; macOS and Linux `${TMPDIR:-/tmp}/agent-skills-<uid>/tasks/`, with `agent-skills-<uid>` mode `0700`, owned by you, not a symlink.
- Never the home or profile folder, a project folder, `$XDG_RUNTIME_DIR`, or loose in the temp directory. If a sandbox blocks the root, use the harness's temp directory, still with a task folder.
- Never keep the only copy of anything needed after the task here. No cleanup required; never delete other tasks' folders.
