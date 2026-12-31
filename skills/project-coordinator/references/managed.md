# Managed Local Turns

Read when the active session lacks complete native controls and the probe reports managed support. This mode needs a shell that can leave a foreground command running while the coordinator continues. Each invocation owns one local process for one turn. No listening network port or permanent service is required.

Use the same slug and owner on every command. Set up the worker with `start`, backend `managed`, no assignment, and `--harness` when the worker should use another installed CLI. Run the helper commands below with the prefix from the skill.

| Operation | Arguments |
| --- | --- |
| Create or continue | `run <worker> "<assignment>" [--memory <subject>...]` in a nonblocking shell task. Retain its handle. The first turn wraps the assignment in the full brief. Later turns resume the recorded session with only the follow-up. |
| Inspect | `status <worker>` shows the session address, current run, latest report, pull request, and recent control receipts. |
| Message | `send <worker> "<instruction>"` in any state. A live Codex turn receives it at once. A live Claude Code or Copilot turn cannot be steered, so the same `run` command delivers it in a follow-up turn when the current one ends; to redirect sooner, `stop` the turn, then `deliver`. For an inactive worker, `deliver <worker>` starts the turn that delivers it, with the same options as `run`. |
| Hand over | `send <successor> --from <worker>` moves a lost or resolved worker's undelivered messages to its successor. |
| Stop | `stop <worker>` during a live turn. The helper ends the worker's whole process tree. Await the original command and verify release. For an idle worker the process already exited. |
| Resolve | With the user's OK and once the command has exited, `resolve <worker> "<final result>"`. The session stays, so `reopen <worker>` followed by `run` continues it. |

| Worker CLI | Turn | Read-only (default) | `--write` |
| --- | --- | --- | --- |
| Codex | Local app server over stdio; steerable | Read-only sandbox | Workspace-write sandbox with network, plus `files/` and the worktree's Git directory as writable roots |
| Claude Code | One headless print-mode run per turn, created with a fixed session ID and resumed by it | Plan mode | Auto mode |
| Copilot | One headless piped-prompt run per turn, created with a fixed session ID and resumed by it | File writes, shell, memory, and built-in MCP servers denied; deny rules override saved approvals. MCP servers you added yourself stay available | All tools allowed; unapproved paths and URLs are still denied, never prompted |

Workers get project context inline in the brief. Write turns can also write the project's `files/` directory for deliverables, never the board, instructions, or memory. Model and effort come from `start`, then the project's `config`, then `config --user`, and apply to every turn. Each CLI has its own defaults.

The VS Code extension hides managed Claude Code workers, except those that a coordinator in the extension itself started. If the user asks to see them there, run `config --show-in-vscode on`, for this project unless they name all projects, and tell them two things: workers that start from now on will show but those that already started usually stay hidden, and while it is on, every turn of every managed Claude Code worker, also of those, names another client to Anthropic, with an unknown effect on plan usage. Never turn it on unasked.

`--full-access` turns the sandbox off for one turn (Codex full access, Claude bypass mode, Copilot all paths). Use it only when the user approves it for that worker, for example when a sandbox still blocks a commit or push. Otherwise route delivery to a worker whose CLI can complete it.

- Default to read-only. Add `--write` to each authorized editing turn only when the parent permits workspace writes. Give every worker its own workspace, as `start` does. Keep the same working directory on reuse, so a read-only worker in the user's checkout needs a successor for edits.
- Workers report through their final message, which starts with `DONE`, `BLOCKED`, or `REVIEW <url>`. The helper records Idle, Blocked, or Review, and records the pull request from `REVIEW <url>` or a `PR: <url>` line. A report with none of the three is recorded as Blocked and flagged; read it before deciding. A report never replaces a recorded pull request; use `record --pr` to switch. Resume a blocked worker with the user's decision as its next turn, or, after you ran a step that they approved, with its result. Inspect reports at natural checkpoints and await outstanding command handles before declaring completion. No idle parent wake-up is assumed.
- Queued and Undelivered mean stored. Accepted means the worker process acknowledged the message; check the resulting work. A message still Queued after a minute may belong to a run whose command has exited: check that command, then follow [Recovery](recovery.md) for the abandoned run. Unverified means the turn ended before confirming it. `status` lists Undelivered and Unverified messages under `undelivered`, and the worker's next turn carries them automatically, marking an Unverified one as a possible repeat. Never retype them. If one is obsolete, use `run` and say so in its instruction.
- One `run` may take several turns to deliver late messages, each with the same access and timeout. It returns the last report as `checkpoint` and the others as `earlier_reports`; read them all. A stop, a failed turn, or a `--full-access` turn ends the run instead, and later messages wait for your next `run` or `deliver`.
- Every process a worker starts ends with its turn, including background servers and builds.
- A turn times out after 1,800 seconds. Use `--timeout <seconds>` for a different bound. An approval request, disconnect, timeout, nonzero exit, or missing final report fails closed. The checkpoint keeps the reason and the worker becomes Lost. Inspect partial changes and the session, then record Stopped with the evidence to resume it. If the session never started, reserve a successor instead. Never bypass a permission decision.
- The user can open a managed worker between turns with the probe's `attach` command. While a Claude Code worker is open, `run` and `deliver` refuse; ask the user to exit it. A Codex turn fails instead and leaves the worker Lost. What they changed reaches you only on a `User changed:` line in the worker's next report, so ask it for a fresh checkpoint afterwards.
