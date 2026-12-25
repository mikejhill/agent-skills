# Intent

Keep one local coordinator conversation responsible for a stream of work while temporary worker sessions handle individual assignments. Match Claude Projects behavior wherever it fits a local CLI, on any supported harness.

## Goals

1. Address a specific worker in both directions, including after it finishes a turn, without losing its useful context.
2. Let the coordinator create, steer, reuse, and terminate workers dynamically. Only the coordinator should be perpetual.
3. Make coordinator activation explicit and repeatable across environments.
4. Recover decisions and ongoing work after compaction or restart.
5. Behave like a Claude Projects conversation: route work instead of doing it, give every worker the same standing context, and show what needs the user.

## Requirements

- Support current Claude Code, Codex CLI, and GitHub Copilot CLI on the local machine without a desktop app or remote execution. The coordinator may run on any of them.
- Detect required capabilities and explain any custom launch flags.
- Define each role at creation from the actual task. Do not maintain a roster of predefined roles.
- Prefer an existing worker when highly relevant and recently active; start fresh when its context has gone stale. Deliver messages to and from individual workers.
- A message to an inactive worker is delivered without the user's help: wake the session with it, or pass it to a successor. Never lose a message silently.
- Keep durable project knowledge separate from live worker state. Keep routine worker activity out of the coordinator context.
- The coordinator does no assignment work itself: it answers quick questions and delegates anything that edits, builds, tests, commits, or needs more than a few reads.
- Every worker starts from the same project instructions and memory index. User preferences about how to run the project are saved on their own.
- Project state is durable user state, keyed by slug, so one project spans repositories.
- Workers own their pull requests through merge, as Projects threads do.
- The coordinator never repeats standing context itself: the helper composes each brief and hands it over by file or stdin, so nothing is paraphrased, mangled by a shell, or paid for twice.
- Worker worktrees live under the user's agent-worktrees data directory, never inside a project root, so every harness uses the same layout.
- Updating the skill never strands a running coordinator: it notices at its next command and upgrades itself, with no version number to bump and no message to every session. Every board schema ever released stays upgradable, proven by tests.
- Renaming the coordinator or a worker, or moving the coordinator to the background, never breaks messages between them.
- Finished workers are resolved only with the user's approval, and a resolved worker can be listed and reopened in its original session, as in Projects.
- Workers start on a default model that the user can set once for all projects, per CLI, and without stopping for routine approvals.

## Log

- 2026-12-13: Requested a reusable local coordinator with explicit activation, dynamic worker lifecycles, and two-way messaging.
- 2026-12-21: Compared with the Claude Projects beta. Requested parity on standing instructions, shared memory, durable state, multi-repository projects, preference saving, fresh-versus-reuse, reporting protocol, a "what needs me" digest, pull request ownership, per-worker model and effort, and direct steering. Asked for compatibility with Claude Code, Codex, and GitHub Copilot. Decisions: pull request ownership matches Projects; worktrees stay under agent-worktrees. Reported that a coordinator did non-trivial work itself (removing a skill) instead of delegating; Projects delegates such work, so the coordinator must too.
- 2026-12-22: [agent] Reviewed against the refreshed skill standards. Added outcome evals that call the skill explicitly, because the existing cases only proved it stays out. They cover delegating a small edit, choosing a fresh worker over a stale one, and saving standing rules. The first run showed that workers edited the user's checkout, because the skill asked for a worktree only for concurrent writers. Every editing worker now gets one, and repository changes are delivered as pull requests by default. Documented `--feedback` and `--base`, which the helper had but the skill did not show.
- 2026-12-22: [operator] Messages were sometimes sent to sessions that were not active; the coordinator must handle this seamlessly. The helper refused a message to an inactive managed worker and dropped one that missed the end of a turn. It now stores every message until a turn confirms it. Native delivery stays with the harness's own tools, so the skill requires a live-state check before each message and names the wake-up operation for each harness.
- 2026-12-22: [operator] Asked for an exact route to upgrade running coordinators, then approved automating it. [agent] The board records a fingerprint of `SKILL.md` and `references/` at `init`, and the helper refuses other commands on a mismatch. Recording it on the board, instead of having the coordinator pass it, also reaches coordinators that predate the check. Helper code is left out of the fingerprint because every command loads it fresh. `status` and `stop` still work, so an upgrade never delays ending a turn.
- 2026-12-22: [operator] Asked for a default worker model, such as the latest Opus, and for every session to start in auto mode, after one started in manual. [agent] The creation command never named a mode, so it followed whatever the machine defaulted to. `brief` now returns the whole command with auto mode and the model, because flags the coordinator fills in itself can be forgotten. Models are kept per CLI, since one shared value sent Claude model names to other CLIs. The built-in Claude default is the `opus` alias rather than a version, so it needs no upkeep.
- 2026-12-22: [operator] Asked whether the coordinator can resolve workers as Projects resolves threads, then approved closing the gaps: resolve and reopen as commands, an approval before resolving, and a list of resolved workers. [agent] Resolved replaces the permanent Retired status, and boards convert on first use. Reopening recreates a removed worktree at its old path, because CLIs look sessions up by folder. The coordinator chooses between a new branch and the old one, since Git cannot tell that a squash-merged branch is finished.
- 2026-12-22: [operator] A worker could not report back after the coordinator session was renamed. [agent] Tested on Claude Code 2.1.354: messages are delivered only by the current name or by a socket address that changes on restart; the old name and the session ID are both refused. Only the session ID survives a rename and a restart, so the brief carries it and the worker looks up the current name before each report. The helper reads the ID from the environment of the session running it, because a board's owner ID may be generated. Reopened workers and workers after a takeover get the same text again, since their briefs name the earlier session. An undelivered report stays in the worker's session, where the coordinator collects it.
- 2026-12-23: [agent] Moving a Claude Code session to the background gives it a new ID, so workers that looked the coordinator up by ID missed it and recovery took it for another session. The helper follows the move through two records that Claude Code keeps but does not document: any problem with them means no known move. Tested on 2.1.354: a fork gets neither record, so it can never take its parent's project. The earlier session can be resumed after a move; while both run, `init` refuses the moved one and workers do not send. Workers get a read-only `locate` command that returns a name only when it is certain.
- 2026-12-23: [operator] Asked whether talking to a worker directly causes issues, and approved a rule that workers report it. [agent] The coordinator never sees such a conversation, so its board and later assignments could contradict the user. The brief now asks for a `User changed:` line for changes to the assignment only, because reporting every exchange would fill the coordinator's context. The line is a report, not an approval.
- 2026-12-25: [operator] Wanted managed workers to show in the VS Code extension, and chose a project setting that is off by default. [agent] The extension reads which client started a session from its first entry and hides `claude -p`. Claude Code keeps another client name set in `CLAUDE_CODE_ENTRYPOINT` (tested on 2.1.357, undocumented). The name also goes to Anthropic, with an unknown effect on plan usage, so only the turn that starts the session has it.
