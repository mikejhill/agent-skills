# Intent

One codified location per persistence level for files agents create outside a project's own content, so agents never write them into the user's profile or projects root.

## Goals

1. Task temp files live in OS temp storage: per-user, auto-cleaned.
2. Each task gets a unique folder (date, time, harness, task) a person can browse.
3. Distinct from the user's location for generated content: task temp files may vanish any time after the task.
4. The projects root holds only projects: no clones, worktrees, reviews, experiments, or one-off outputs as new top-level folders.
5. Each persistence level has one location: task-only (OS temp), cross-task disposable and kept output (wherever the user's own rules say, else ask), new project (projects root). The instruction names no skill and no skill-defined folder.
6. Very concise.

## Requirements

- Windows `%TEMP%`, Unix `${TMPDIR:-/tmp}`. Not `$XDG_RUNTIME_DIR` (small tmpfs, removed at logout).
- Root `agent-skills/tasks/` (Unix `agent-skills-<uid>`, `0700`), beside the library's per-skill temp folders.
- No sweep or mandatory cleanup; OS cleanup (Storage Sense, macOS 3-day `$TMPDIR` purge, `systemd-tmpfiles`) owns deletion.
- Shared root instruction: applies to every harness. No coupling to named skills.

## Research (2026-11-28)

- Claude Code: per-session scratchpad under OS temp (`<tmp>/claude-<uid>/<project>/<session>/`). Model followed here.
- Codex CLI: no per-task temp folder; sandbox allows `$TMPDIR` and `/tmp`. Session logs use date folders.
- Copilot CLI: session state under `~/.copilot/session-state/<id>/`.

## Log

- 2026-11-28: [operator] "A prior instruction directed agents to use a temp directory. This was recently removed under the impression that harnesses would consistently direct toward standard temp directory locations. However, recent agent runs have proven otherwise, such as by using immediate sub-paths of my user profile." Wants OS-standard isolation and auto-cleaning, date/session/task uniqueness, harness-aligned, human-navigable.
- 2026-11-28: [operator] "Make sure this remains very concise." [agent] Cut to four rules; dropped code snippets.
- 2026-11-28: [agent] Codex (gpt-6.2-astra) fixes: verify the Unix root mode on reuse, ignore relative `TMPDIR`, suffix on name clashes, defer to locations the user or a skill names, and treat OS cleanup as possible, not guaranteed.
- 2026-11-28: [agent] Codex round 2: create the Unix root on first use; Windows `%TEMP%` must be absolute and inside the profile. Skipped a trusted-parent check for `TMPDIR`: threat model is a personal machine, and conciseness wins. Stopped after two rounds.
- 2026-12-19: [operator] "Claude and Codex have been creating projects in my ~/Projects/ folder too readily over time, including for temporary work which should live under a temp directory of some sort." Example: a top-level folder holding one spreadsheet, made for a simple one-off. [agent] Found review worktrees, empty probe folders, scratch script folders, and one-off reports as top-level folders. Added a rule: new projects-root folders only for a new project or a long-lived checkout the user asked for; one-off deliverables go to the user's generated-content location.
- 2026-12-19: [agent] Astra round 1: the user's generated-content folder is exempt from the projects-root rule.
- 2026-12-19: [operator] "Ensure our instructions do not suggest using these directories [`_backups/`, `_deleted/`, `temp/`, `.tmp/`]; we should have codified locations for temporary files, including locations for varying expectations of persistence (e.g., the _meta/scratch/ directory vs. the OS temp directory)." [agent] Renamed the instruction to Agent File Locations (file name kept so synced copies update in place) and replaced the prose with a persistence table; backups taken before an edit go to the task folder; named catch-all folders are banned at the projects root.
- 2026-12-19: [agent] Astra round 3: worktrees another agent writes to get their own row (user's worktree location), because Codex's Windows sandbox refuses writable roots under `%TEMP%`. Stopped after three rounds.
- 2026-12-19: [operator] PR review: the table named `_meta/` and `_meta/scratch/`, coupling it to a skill: "This is coupled to the `meta-workspace` skill, which violates my principles on skill and instruction coupling." [agent] Those rows now point to the user's own locations for cross-task scratch and generated content, else ask; the projects-root ban defers to folders the user's own rules place there.
- 2026-12-19: [operator] "What is 'my worktree location'? Is this defined somewhere else?" [agent] It was undefined in the instruction, so the writable-worktree row now names the path itself: `${XDG_DATA_HOME:-~/.local/share}/agent-worktrees/`, persistent and outside `%TEMP%`.
