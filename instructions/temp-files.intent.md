# Intent

One predictable, OS-cleaned place for files that serve only the current task, so agents never write them into the user's profile or project folders.

## Goals

1. Task temp files live in OS temp storage: per-user, auto-cleaned.
2. Each task gets a unique folder (date, time, harness, task) a person can browse.
3. Distinct from the user's location for generated content: task temp files may vanish any time after the task.
4. Very concise.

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
