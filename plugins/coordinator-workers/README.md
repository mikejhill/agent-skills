# Coordinator Workers

A Claude Code mod that shows the workers of a [`project-coordinator`](../../skills/project-coordinator/README.md) session while you view that session in the terminal. It draws nothing in other sessions, and nothing in Claude Desktop or other apps.

- **Summary above the prompt**: how many workers wait on you or are in review, landing, working, or idle. It is hidden when there are none.
- **`/workers` pane**: every open worker with its status, time since the coordinator last recorded it, pull request, and checkpoint. It flags workers idle for 7 days or more and undelivered messages. Resolved workers are behind a button.
- **Details**: a worker's full role and checkpoint, model, branch, pull request, and undelivered message count.
- **Notifications**: when a worker becomes Blocked, Lost, or ready for Review.

## Use

| Key | What it does |
| --- | --- |
| Tab | Moves between workers and buttons |
| Enter | Opens the worker, or presses the button |
| `r` | Shows or hides resolved workers |
| `b` | Back to the list |
| `o` | Opens the pull request in the browser |
| `c` | Copies `claude attach <id>` (native Claude workers only) |
| `a` | Sends the coordinator a visible prompt that asks about the worker |
| Esc | Closes the pane |

The arrow keys scroll when the list is taller than the pane. The pane sits beside the conversation in a wide terminal and above the prompt in a narrow one.

## Install

Requires Claude Code 2.1.287 or later, Python 3.10 or later, and a `project-coordinator` skill with the `workers` helper command.

```bash
claude plugin marketplace add mikejhill/agent-skills
claude plugin install coordinator-workers@mikejhill
```

To try it from a clone for one session, resume a coordinator with `claude --plugin-dir plugins/coordinator-workers --resume <session-id>`. A clone uses the skill beside it. An installed plugin uses the skill in your Claude configuration folder or `~/.agents/skills`.

Two options in `/config` cover other setups: **Coordinator Helper** is the full path to the skill's `scripts/coordinator` folder, and **Python** is the Python to run it with (on Windows, the full path of a `pythonw.exe`).

## Behavior

- A session shows a board only when its session ID is the board's owner. The ID stays the same after a resume. `/clear` starts a new session, so the workers disappear until you resume the coordinator.
- The mod looks for a board when a session starts or changes and after each turn. With open workers it checks the times of the board files every 5 seconds while the summary or the pane shows. It starts the helper only after one of them changed, when you run `/workers` or press Show Resolved, or after a turn if the last read failed.
- On Windows it starts the helper with `pythonw.exe`, which has no console window. It looks for one in `PATH` and in `%LOCALAPPDATA%\Programs\Python`, and never uses `python.exe`, `py`, or a Microsoft Store alias.
- When a board cannot be read, the last data stays and is marked Not Updating.
- It only reads. It never changes the board or messages, stops, resolves, or reopens a worker. It sends nothing over the network. Ask Coordinator starts an ordinary turn, which uses your account.

## Development

```bash
claude plugin validate plugins/coordinator-workers --strict
claude plugin test plugins/coordinator-workers
```

The board reader is the skill's `scripts/coordinator/src/coordinator/view.py`, tested in `test_view.py` against every released board schema.
