# Intent

Give every agent, in every harness, one predictable place for files that serve only the current task, so they land in OS-managed temp storage and never in the user's profile or project folders.

## Goals

1. Task temp files (generated scripts, execution output, intermediate analyses) go to the OS temp directory, where the OS isolates them per user and cleans them automatically.
2. Each task gets its own folder, unique by date, time, harness, and task.
3. A person can find a task's files by browsing: date folder, then time-ordered task folders.
4. Distinct from the user's location for generated content (documents, reports, scratch the user may revisit): task temp files matter only to the task and may be deleted at any time after it.

## Requirements

- Windows `%TEMP%`, macOS `$TMPDIR`, Linux `${TMPDIR:-/tmp}`.
  - Not `$XDG_RUNTIME_DIR`: the spec limits it to small runtime files, it is often a size-capped tmpfs, and it is removed at logout.
  - OS cleanup: Windows Storage Sense and Disk Cleanup; macOS removes unaccessed `$TMPDIR` files after about 3 days and on reboot; Linux `systemd-tmpfiles` ages `/tmp` (10 days by default) or clears it on reboot when it is tmpfs.
- Root `agent-skills\tasks\` (Unix `agent-skills-<uid>/tasks/`, owner-only), beside the library's existing per-skill temp folders `agent-skills/<skill>/`, so all agent temp storage sits in one place.
- Folder `<YYYY-MM-DD>/<HHMMSS>-<harness>-<slug>/`: day folders keep the listing short; time first sorts tasks; harness and slug say who made it and why.
- Exclusive create; reuse within the task.
- No mandatory cleanup or sweep: the OS cleans the location. Agents never delete other tasks' folders.
- A harness sandbox that blocks the root falls back to the harness's own temp directory, still with a task folder.
- Shared root instruction, not a harness folder: the rule applies to every harness, and each harness's defaults differ (below).
- No coupling: refers to "the user's location for generated content", never a named skill.

## Research (2026-11-28)

| Harness | Temp behavior |
| --- | --- |
| Claude Code | Per-session scratchpad under OS temp: `<tmp>/claude-<uid>/<project-slug>/<session-id>/scratchpad` (override `CLAUDE_CODE_TMPDIR`); exposed to the model only in some surfaces. |
| Codex CLI | No per-task temp folder. The sandbox allows writes to the workspace, `$TMPDIR`, and `/tmp`; agents pick paths themselves. Session logs use date folders: `~/.codex/sessions/YYYY/MM/DD/`. |
| GitHub Copilot CLI | Session state under the profile: `~/.copilot/session-state/<session-id>/`; no OS-temp convention for agent files. |

The harnesses disagree, and agents without guidance wrote temp files into immediate subfolders of the user profile. Claude Code's design (OS temp, per-user, per-session folder) is the model followed here; Codex's date folders inform the date level.

## Log

- 2026-11-28: [operator] "A prior instruction directed agents to use a temp directory. This was recently removed under the impression that harnesses would consistently direct toward standard temp directory locations. However, recent agent runs have proven otherwise, such as by using immediate sub-paths of my user profile."
- 2026-11-28: [operator] Wants a standard location that "align[s] with operating system standards to ensure isolation and auto-cleaning, retain[s] date, session, and/or task uniqueness, follow[s] patterns used by popular harnesses, and remain[s] intuitive, including when human navigation is required." Temp files are "constrained to the task at hand" and "expected to be deleted periodically by external processes."
- 2026-11-28: [agent] Created as its own instruction file (one subject per file). Kept it small: the removed scratch-root rule's sweep, `KEEP` markers, and unsaved-work checks are dropped, because OS cleanup owns deletion and work that must last never belongs here.
