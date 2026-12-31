# Project Coordinator

Keep one conversation in charge of local workers across a stream of related assignments, the way a Claude Projects conversation runs threads.
Supports Claude Code, Codex CLI, and GitHub Copilot CLI on Windows, macOS, and Linux.

## Use

Invoke explicitly in an interactive session. Give each project a short slug; one project can span several repositories.

- Claude Code: `/project-coordinator Use project exports. Investigate the two failures independently.`
- Codex CLI: `$project-coordinator Use project exports. Investigate the two failures independently.`
- Copilot CLI: ask it to use the project-coordinator skill with the same request.

Then send ordinary follow-ups such as "Have the worker that isolated the date bug test leap years." The coordinator answers from what it already knows and hands everything else to a worker: even small edits, and questions that need code or documents read, such as "why does this test fail?". Say "do it here" to override that for one request. Small tasks take longer this way and use more tokens, and the coordinator stays free for your next message.

Things to tell it, which it saves for the project:

- Standing rules for every worker, such as the branch to start from or the checks to run. They go in `INSTRUCTIONS.md`.
- How to run the project: "at most two workers at once", "propose workers before starting them", "use a smaller model for workers". Add "for all my projects" to make a setting the default everywhere.
- "What needs me?" for a digest of blocked work, pull requests ready for review, and work in progress.

Workers open pull requests for concrete changes and own them until they merge: the coordinator checks them and sends failing checks or review comments back to the owning worker. Say "End coordination" to close the project session. To recover in a fresh chat, invoke again and ask to resume the same slug.

Messages reach workers that have gone idle or stopped: the coordinator checks the session first, wakes it with the message, or hands the message to a successor. Undelivered messages stay on the board and appear in the digest. You can rename the coordinator or a worker session at any time, or move the coordinator to the background: both sides look each other up again before each message.

When a worker has nothing left to do, the coordinator suggests resolving it and waits for your OK, as Claude Projects does with threads:

- "Resolve the parser worker" hides it from the lists and removes its worktree. Its session, branch, and last report stay. To skip the question, say something like "resolve workers without asking once their pull request merges".
- "What have we resolved?" lists the resolved workers.
- "Reopen the parser worker and have it cover tabs too" continues its original session, with a new worktree if the old one was removed. A session that the CLI has since deleted cannot continue, so a new worker takes over from its last report.
- In Claude Code, the workers panel below has buttons for both. They act at once and cost no turn.

When a worker needs you, the coordinator asks in its own conversation, and you answer there. It passes a decision on in your words. For a step that needs your approval, such as posting comments, the worker prepares the step, the coordinator shows it to you, and after your yes it runs exactly that step itself. An approval is never sent on to a worker, so nothing that a worker receives can pass for your yes. Claude Code holds to the same rule: it never takes a message from another session as your consent.

You can still talk to a worker directly: open it with the command the probe lists under `attach`, or from the panel of the plugin below. When you change its scope, a requirement, a priority, or a decision, it reports that to the coordinator, which updates its plan. A managed worker can only do so in its next report, so tell the coordinator yourself if it matters sooner. Give new tasks, and changes that affect several workers, to the coordinator. Avoid `/clear` in a worker, which starts a session the board does not know, and open a managed worker only between turns.

In Claude Code, in a terminal or the VS Code extension, the [coordinator-workers](https://github.com/mikejhill/agent-skills/tree/main/plugins/coordinator-workers) plugin shows the workers above the prompt and in a panel that stays open. It reads the board through the helper's `workers <session-id>` command, which never changes it. Its **Status Update** button checks every open worker with the helper's `check <session-id>` command: which sessions run, how the pull requests are, and so what each worker needs next, without a turn of the coordinator.

### Reused or New Worker

A model provider keeps a session's history in a prompt cache for a while after each turn. Reusing a worker within that time costs little, and later its whole history is paid for again. The coordinator reads from each worker's session files how large the context is and whether the cache is still warm, and shows it as `cache` in `status`:

- Related work goes to a worker that is warm, or whose context is under 50,000 tokens. Otherwise a new worker starts from the project memory and the last report.
- Unrelated work always gets a new worker, and a pull request stays with the worker that owns it.

| Worker CLI | How the lifetime is known |
| --- | --- |
| Claude Code | From the session's own requests: one hour or five minutes |
| Codex | Assumed to be 30 minutes, the [least that OpenAI's API promises](https://developers.openai.com/api/docs/guides/prompt-caching) for GPT-5.6 and later. A worker shown as cold can still be warm |
| Copilot | Unknown. The coordinator takes a worker as cold after an hour |

### Worker Model and Approvals

- Claude Code workers run on the `opus` alias, which is the latest Opus your installed Claude Code knows. Keep the CLI updated, since an old version resolves the alias to an older model. Codex and Copilot workers use their own CLI's default.
- Change the default by telling the coordinator, for example "use Sonnet for Claude workers in all my projects". A choice for one worker beats the project's, which beats the one for all projects.
- Claude Code workers start in auto mode. Managed workers use it for turns that edit and plan mode for read-only turns. If auto mode is unavailable, Claude Code falls back to asking for approval.
- A worker already waiting on approvals keeps its mode. Tell the coordinator to replace it.
- The coordinator is your own session, so its model and mode come from your CLI settings.

### Updates

Update the skill at any time, even while coordinators are running. Each one notices at its next command, rereads the skill, upgrades its board, and carries on with the same workers. An idle coordinator does this when you next use it. This also covers coordinators started before the check existed. You are asked only when an old project has several boards and none can be matched to the session.

## Requirements

- Python 3.10+ with SQLite, Git, and a signed-in local CLI with permission to run the helper and write user state. Pull request tracking needs a signed-in GitHub CLI.
- Folder trust: the coordinator marks each workspace it makes for a worker, and nothing else, as trusted in that worker's CLI, so nobody is asked. The trade-off: hooks, settings, and helper commands in any repository you give it work on run without a trust prompt, also in repositories you did not write. To decide each time instead, turn it off with `config --user --trust-workspaces off`. For a worker that reads your own checkout or folder, the coordinator asks you in its own conversation and saves your yes in the CLI's own file:

  | CLI | Without trust | A yes to a repository covers | A yes to another folder covers | Saved in |
  | --- | --- | --- | --- | --- |
  | Claude Code | Starts no background worker | All its worktrees | Its subfolders, but no repository inside | `.claude.json` |
  | Codex | Leaves out `.codex` settings, hooks, and rules | All its worktrees | That folder alone | `config.toml`, written by Codex itself |
  | Copilot | Leaves out the repository's MCP servers, hooks, and settings | Everything below it, but no worktree elsewhere | Everything below it | `config.json` |

  Managed Claude Code workers run headless, which needs no trust. This is how Claude Code 2.1.358, Codex 0.180, and Copilot 1.0.129 behave.
- Claude Code native workers need background sessions and local cross-session messaging. Keep all sessions on the same side of the Windows and WSL boundary.
- Codex native workers need its multi-agent tools: launch `codex --enable multi_agent_v2` if needed. Codex managed workers need local App Server support and concurrent shell commands.
- Copilot uses managed workers: one headless turn per step, resumed by session ID. Its session management tools work as native workers only when enabled in its settings and verified.
- The VS Code extension hides managed Claude Code workers, except those that a coordinator in the extension itself started. To see new ones there, ask the coordinator to show workers in VS Code (`config --show-in-vscode on`). It is off by default: it sets a variable that Claude Code does not document, so an update can break it, and while it is on, all managed Claude Code workers, also those that already started, name `project-coordinator` as their client to Anthropic. Whether that changes how plan usage counts is unknown. Workers that already started usually stay hidden.
- Managed workers can use any installed CLI, so a coordinator on one harness can run workers on another.

## Results and Side Effects

Each project keeps a SQLite board, `INSTRUCTIONS.md`, a `MEMORY.md` index with subject files in `memory/`, and deliverables in `files/`. They live in the user state directory under `agent-skills/project-coordinator/<slug>/`: `%LOCALAPPDATA%` on Windows, `~/Library/Application Support` on macOS, and `${XDG_STATE_HOME:-~/.local/state}` on Linux. Settings for all projects are in `user.sqlite3` beside the project directories. The helper reports the exact directory and adopts a project's board from the older cache location on first use; when several repositories had boards under one slug, it asks which to adopt.

Each worker has its own workspace, so workers never share files by accident. Worktrees go under `${XDG_DATA_HOME:-~/.local/share}/agent-worktrees/<slug>/<repository>/<worker>` unless `config --worktree-root` names another absolute path. The coordinator removes each one when you agree to resolve its worker, unless it holds uncommitted changes. A worker without a repository gets an empty folder at `<slug>/no-repository/<worker>` there. It stays after the worker is resolved, and you can delete it.

Workers consume account usage, use the CLI's configured model services, and can modify authorized workspaces and push branches. Reports and session IDs persist locally in plaintext. Permission prompts may require your action. No service restarts the coordinator after exit, and nothing wakes a worker when CI or a review changes: the coordinator checks at its own checkpoints.
