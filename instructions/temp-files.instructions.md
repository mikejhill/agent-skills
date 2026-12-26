---
name: Agent File Locations
description: Where agents put temporary, scratch, backup, and one-off files, by how long they must last, so none land in the projects root or profile folder.
applyTo: "**"
---

# Agent File Locations

Pick the location by how long the file must last, unless the user or a skill names another. The projects root is the folder that holds the user's project checkouts, such as `~/Projects`.

| Must last | Examples | Location |
| --- | --- | --- |
| Current task only | Generated scripts, command output, logs, intermediate analyses, read-only clones and review worktrees, throwaway trials, backups taken before an edit | Task folder under the OS temp directory (below) |
| Until merged or discarded | Worktrees another agent writes to, which a sandbox may refuse under temp | `${XDG_DATA_HOME:-~/.local/share}/agent-worktrees/<repo>--<suffix>/` (Windows `%USERPROFILE%\.local\share\agent-worktrees\`) |
| Across tasks, still disposable | Experiments or prototypes the user will revisit | The user's location for cross-task scratch, else ask |
| Kept output | One-off reports, spreadsheets, exports, notes, specs, scripts | The project's own files when it ships with one, else the user's location for generated content, else ask |
| A new project | A repository the user asked for | A new folder in the projects root |

- Task folder: `<task-root>/<YYYY-MM-DD>/<HHMMSS>-<harness>-<slug>/`, local time, for example `2026-11-28/154417-claude-pr-review/`. Create it exclusively (on a clash append `-2`, `-3`) and reuse it for the whole task. OS cleanup may delete it, but is not guaranteed. Never keep the only copy of anything needed after the task there, and never delete other tasks' folders.
- Task root: Windows `%TEMP%\agent-skills\tasks\`, with `%TEMP%` absolute and inside the user profile; macOS and Linux `<TMPDIR or /tmp>/agent-skills-<uid>/tasks/`, ignoring a relative `TMPDIR`. Create `agent-skills-<uid>` with mode `0700` if absent, then verify it is a directory you own, not a symlink, with mode `0700`; stop otherwise. If a sandbox blocks the root, use the harness's temp directory, still with a task folder.
- Never create any other folder or file in the projects root unless the user's own rules place a folder there: no clones, worktrees, reviews, experiments, backups, or one-off outputs, and no catch-all folders such as `temp`, `.tmp`, `_backups`, or `_deleted`. Never use the home or profile folder, `$XDG_RUNTIME_DIR`, or loose files in the temp directory.
