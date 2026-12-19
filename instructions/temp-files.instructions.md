---
name: Task Temp Files
description: Where agents put temporary files that serve only the current task, such as generated scripts, command output, and intermediate analyses.
applyTo: "**"
---

# Task Temp Files

Put files that serve only the current task (generated scripts, command output, intermediate analyses, read-only clones) in one task folder under the OS temp directory, unless the user or a skill names another location. Treat them as disposable: OS cleanup may delete them, but is not guaranteed.

- Path: `<task-root>/<YYYY-MM-DD>/<HHMMSS>-<harness>-<slug>/`, local time, for example `2026-11-28/154417-claude-pr-review/`. Create it exclusively (on a clash append `-2`, `-3`) and reuse it for the whole task.
- Task root: Windows `%TEMP%\agent-skills\tasks\`, with `%TEMP%` absolute and inside the user profile; macOS and Linux `<TMPDIR or /tmp>/agent-skills-<uid>/tasks/`, ignoring a relative `TMPDIR`. Create `agent-skills-<uid>` with mode `0700` if absent, then verify it is a directory you own, not a symlink, with mode `0700`; stop otherwise.
- Never the home or profile folder, a project folder, `$XDG_RUNTIME_DIR`, or loose in the temp directory. If a sandbox blocks the root, use the harness's temp directory, still with a task folder.
- Never create a folder in the projects root (the folder that holds the user's project checkouts) for a clone, worktree, review, experiment, or one-off output. Add one there only when the user asks for a new project or a checkout they will keep working in, or when it is the user's folder for generated content. A one-off deliverable the user keeps goes where the user's rules for generated content say.
- Never keep the only copy of anything needed after the task here. No cleanup required; never delete other tasks' folders.
