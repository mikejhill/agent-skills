# Coordinator Workers

A Claude Code mod that shows the workers of a [`project-coordinator`](../../skills/project-coordinator/README.md) session while you view that session in the terminal or in the VS Code extension. It draws nothing in other sessions, and nothing in Claude Desktop or other apps. It also [keeps an idle coordinator small](#idle-compaction), wherever that runs. Only the short answer to a press shows in every app that is connected to the session.

- **Summary above the prompt**: how many workers wait on you or are in review, landing, working, or idle. It shows only while the panel is not on screen, and names the command that opens it.
- **Workers panel**: every open worker with its status, time since the coordinator last recorded it, cost, and pull request. Blocked, Lost, and Review workers also show the first line of their checkpoint. It flags workers idle for 7 days or more and undelivered messages. Resolved workers are hidden until you ask for them. The project's name is at the top. The coordinator chose it when it started the project; its board, memory, and files are kept under that name.
- **Status update**: one press checks every open worker and [says what each needs next](#status-update).
- **Context and compaction**: how full the coordinator's own conversation is, and [what will compact it next](#context-and-compaction).
- **Cost**: an estimate in dollars at list price for Claude Code workers, which your plan may already cover, and the tokens for Codex workers. `+` means that a model without a known price is left out, and `…` that the history is not read to its end, because it is long or could not be read. Requests that Claude Code does not log are missing until the session exits. Copilot workers have none.
- **Details**: a worker's state, pull request, and undelivered messages first, then its last checkpoint, role, model, cost, and branch.
- **Other mods**: the summary comes before the lines that other mods draw above the prompt.
- **Notifications**: when a worker becomes Blocked, Lost, or ready for Review.
- **Idle compaction**: a large coordinator that waits for you is [compacted before its prompt cache expires](#idle-compaction), so that your next message does not pay for the whole conversation again.

## Use

The panel opens by itself, without taking the keyboard, when the session coordinates a project and the terminal is at least 144 columns wide. In a narrower terminal, run `/workers`. After that it opens by itself from 110 columns, until you close it.

| Key | What it does |
| --- | --- |
| Ctrl+X Tab | Goes from the prompt to the panel. A click on the panel does too. For a shorter key, [set your own](#go-to-the-panel-with-one-key) |
| Esc | Goes back to the prompt. The panel stays open |
| `↑` `↓` | Moves the highlight between workers. Scrolls in the details |
| Enter | Shows the worker's details, or presses the button |
| `/` | Searches the workers |
| `o` | Opens the worker's session in a new Windows Terminal tab (Windows only) |
| `s` | Opens it in a split pane on the right (in Windows Terminal, see below) |
| `c` | Copies the command that opens the session |
| `p` | Opens the pull request in the browser |
| `a` | Puts a question about the worker in the prompt, after anything you typed there. Change it if you like, and send it to the coordinator |
| `r` | Resolves the worker, or reopens a resolved one, at once |
| `u` | [Checks every open worker](#status-update) and groups the list by what each needs next |
| `d` | After that, puts one prompt about the workers left to the coordinator in the prompt box |
| `h` | Shows or hides resolved workers |
| Enter on a heading, or a click | Folds or unfolds that group. A search looks into folded groups too |
| `b` | Goes from the details back to the list, and from a status update back to the list by status |
| Tab | Moves between workers and buttons |
| Ctrl+X X | Closes the panel, from inside it |

The keys act on the highlighted worker, in the list and in the details alike. While the highlight is on a button, the worker's name is bold. A dim key cannot do anything for that worker, and pressing it says why.

The top of the panel shows the keys, which you can also click. If another mod has buttons above the prompt, the first press of that key goes to those and the next one to the panel.

### Go to the Panel with One Key

Claude Code can use one key for both directions, also while the prompt has text. Run `/keybindings`, add this block to the `bindings` list, and save:

```json
{ "context": "Chat", "bindings": { "ctrl+q": "abovePrompt:focus" } }
```

Claude Code and Windows Terminal give Ctrl+Q no meaning by default. Editors do, so in the terminal of one, pick a key that it leaves free. A single letter or symbol works too, but then you cannot type it in the prompt. Do not use Tab, which completes commands and file names. The panel names your key from the next turn on. The mod cannot set it for you.

### Search

Press `/` and type. The list shows what fits, and the best match gets the highlight. Enter or `↓` goes to it, where the keys work as usual. Esc clears the search.

A name fits when it has your letters in that order, so `lgfx` finds `login-fix`. Status, branch, pull request, role, and checkpoint have to contain the text as you type it. Several words must all fit. The search covers resolved workers only while they are shown. The panel says how many workers match.

### In the VS Code Extension

The panel sits beside the conversation when the chat is at least 800 pixels wide, and above the prompt otherwise. The keys above do not exist there, because VS Code gives a mod's buttons none. Each worker shows its full name, its status and when that was last updated, its cost and pull request, and the start of its last checkpoint. **Open** goes to its session, **Resolve** or **Reopen** [does that at once](#resolve-or-reopen-a-worker), and **Details** shows the rest and the other actions. The arrow in front of a heading folds that group. The search field is always at the top; Enter there shows the best match. A button that cannot do anything for the worker is left out. **Side** shows only when you set **Side Key** to Always. In the terminal inside VS Code, everything works as in any terminal.

- **Keyboard**: VS Code has no shortcut that leads to a mod's panel. Type `/workers` and press Enter while Claude is idle: the panel takes the keyboard. Then Tab moves on, Enter presses, and Esc goes back. After a button that changes the panel, such as **Details**, the keyboard starts again at the top of the panel. If Claude is busy or the prompt has text, VS Code gives it to the prompt instead.
- **Open a session**: press **Open** in a worker's row or its details. The conversation opens in a chat tab, never in a terminal. The extension shows a session only in a window of its folder or repository. So a worker opens beside the coordinator if it works in the coordinator's folder or in a worktree of the same repository. Any other worker opens in a VS Code window of its own folder (Windows only). If that window is in Restricted Mode, trust the folder and press **Open** again. VS Code can ask whether the extension may open the link. The coordinator stays open in its own tab, which is the way back to the panel.
- **Background workers**: the extension cannot attach to a running process. So **Open** ends the background process of an idle worker first, and the tab continues the same conversation, under the same name. The coordinator can message the worker there, and wakes it in the background after you close the tab. The extension chooses the permission mode of the tab from its own settings. A worker in the middle of its work keeps its process and does not open: the message says so and copies the command that shows it in a terminal. Press **Open** again when it is idle. If the coordinator gives it work in the same second as your click, that turn can end; the conversation keeps the assignment, so tell the worker to go on.
- **Managed Claude Code workers**: the extension lists those that a coordinator in the extension started. For one in a terminal, there is a setting that is off by default: ask the coordinator to show workers in VS Code. Workers that already started usually stay hidden; read what it does in the [README of the skill](../../skills/project-coordinator/README.md#requirements) first. Close the tab before the coordinator gives the worker more work.
- **All other workers**: they have no **Open**, because the extension hides or does not know their sessions. To stay in VS Code, press **Copy Command** and paste the command in the terminal of VS Code. For a managed worker, go to its folder there first.

### Status Update

Press `u`, or **Status Update** in VS Code, when workers have piled up. The skill's helper asks Claude Code which sessions run and GitHub how each pull request is. That takes a few seconds and costs no turn. The list is then grouped by who has to act, and each worker says why:

| Group | Who is in it | What to do |
| --- | --- | --- |
| Needs You | Waits for an answer or for you to trust its folder, was reopened by you, is blocked, or has a pull request to review, merge, or give up | Answer in the coordinator's conversation, or open the pull request or a worker that you reopened |
| Ready to Resolve | Its pull request is merged, and nothing else is open | Resolve it |
| Needs the Coordinator | Failing checks, conflicts, review comments, a lost session, a question from the worker, undelivered messages, or work that stopped without a recorded result | **Draft Follow-Up** |
| Unclear If Finished | Idle without a pull request, or with one that could not be read. Only its conversation tells whether it is finished or still relevant | **Draft Follow-Up**, or resolve it yourself |
| In Progress | Works, or waits for checks or an automatic merge | Nothing |
| Changed Since the Update | Is new, or its record changed after you pressed | Press again for its state |

- **Draft Follow-Up** (`d`) puts one prompt in the prompt box, which asks the coordinator to get the stuck workers going and to say which of the unclear ones are finished or no longer relevant. It resolves none without your OK. Nothing is sent until you send it.
- The status update never resolves a worker, sends a message, or changes the board. All other keys and buttons work as in the normal list.
- It is a snapshot, and the panel says how old it is. **Back** (`b`), or **Back to All Workers** in VS Code, returns to the list by status.
- Pull requests need the [GitHub CLI](https://cli.github.com), signed in. Codex and Copilot sessions cannot be asked, so for those the board's record counts, for up to a day while it says that they work.

### Resolve or Reopen a Worker

One press is enough, and it costs no turn: the skill's helper does the work, not the coordinator, which sees the result when it next reads its board.

- **Resolve** ends the idle background process of the worker, takes it off the list, and removes its worktree. The conversation, the report, the branch, and the pull request stay.
- **Reopen** undoes that: the worker is back in the list, with its conversation, and its worktree is back on its branch. If the branch is gone, it gets a new one from the default branch. To reopen a worker, press `h` to show the resolved ones and `r` on the worker. In VS Code, unfold **Resolved** and press **Reopen**. Then open the session, or tell the coordinator what the worker should do next.
- **A worker that is working**, or waits for an answer in an open dialog, is not resolved. Wait until it is idle, or ask the coordinator to stop it.
- **The worktree stays** if it has uncommitted changes, ignored files that may be yours (such as `.env` or build output in `dist`), submodules, or no branch, or if another worker, an open tab or terminal, or a program such as a dev server uses it. Folders like `node_modules` and `.venv` do not count. On macOS and Linux, only Claude Code sessions are noticed, so exit other programs first. The message says why, and where it is.
- **The coordinator has to do it** for a worker that has not started yet, and for the few whose session only the coordinator can end. The message says so.

### Open a Worker's Session

`s` shows when Claude Code runs in Windows Terminal, and in every background session on Windows, because Claude Code does not tell those which terminal shows them. If you open a background session elsewhere, such as in an editor, `s` splits your last Windows Terminal window instead, or opens a new one if there is none. If `s` is missing in Windows Terminal, the shell was probably started outside it, such as from the Start menu. Set **Side Key** in `/config` to Always.

A split pane takes half the width. If fewer than 110 columns are left for the coordinator, the panel moves above the prompt. Windows Terminal splits the pane in use in the window you used last. That is the coordinator's, unless you switch in the second after the key press.

- **Claude background worker**: opens at any time, also in the middle of a turn. A stopped one starts again from its saved conversation. Press `←` on an empty prompt or run `/exit` to leave it running.
- **Managed worker** (Claude Code, Codex, or Copilot): opens between turns, in the worker's folder. Exit it before the coordinator gives it more work. While a Claude Code worker is open, the coordinator's turn is refused, because it would split the conversation. A Codex worker's turn fails and the worker becomes Lost. The details say so while a turn is running.
- **Resolved worker**: opens to read, as long as its folder exists. Reopen it before you give it work.

The CLI can ask something first: Claude Code whether to trust a folder that is new to it, and Codex whether to update, with Update Now already selected. A tab that closes at once had an error. Copy the command and run it in an open terminal to read it.

The CLI can be a program or a script, such as the `claude.cmd` that npm installs. If the tab cannot be opened, the command is copied instead, and the message gives the reason. Opening needs Windows Terminal 1.18 or later, with its `wt.exe` alias on (Windows Settings, App execution aliases). The tab gets your normal Windows environment, not that of the coordinator's terminal, so a `CLAUDE_CONFIG_DIR` that is set only there does not reach it. On macOS and Linux, copy the command and run it in another terminal. A managed worker's command has to run in the worker's folder.

You can talk to a worker directly. It reports to the coordinator when you change its task. Do not use `/clear` in a worker: that starts a new session, which the board does not know.

After you close the panel, it stays closed in that session until you run `/workers`. A resume keeps this. A session moved to the background opens the panel again. The panel sits beside the conversation in a wide terminal and above the prompt in a narrow one.

### Context and Compaction

The lines below the project's name are about the coordinator's own conversation, not the workers':

```text
Context: 142k of 1.0M (14%)
Compacts: in 33m if idle · at 367k
```

- **Context**: its size in tokens as of the last response, and what the model can hold. After a compaction the size is not known until the next response.
- **Cache Expired**: the next message sends the whole conversation again at the full price. Shown behind the size.
- **in 33m if idle**: when [idle compaction](#idle-compaction) starts. Every request moves it. It is left out when none is set, such as after an attempt that failed or came during a turn. The next request sets it again.
- **Not Compacted: 15h · …**: how long ago the last idle compaction did not happen, and why, such as an expired cache, a board that could not be read, or the answer of Claude Code. The line stays until the conversation is compacted, by whatever means. The reason is also in Claude Code's debug log (`claude --debug`).
- **when idle from 100k**: the conversation is still too small for idle compaction, which starts at that size.
- **at 367k**: the size at which Claude Code compacts by itself, idle or not. There is no time for it, because it depends on how fast the conversation grows. `automatic is off` means that you turned it off in Claude Code.

While the panel shows, it reads these figures from Claude Code every 5 seconds, which costs no tokens. Until the first response of a session that just started or resumed, `at` is left out, because Claude Code does not know it yet.

### Idle Compaction

Claude Code sends the whole conversation with every message. The part in the prompt cache costs little, but the cache expires after a pause: one hour on a Claude subscription, five minutes with an API key or usage credits ([Claude Code's documentation](https://code.claude.com/docs/en/prompt-caching#cache-lifetime)). A coordinator runs for days with few messages, so without this most of them would pay for the full history.

- **When**: the coordinator is idle, has 100,000 tokens or more, and a sixth of its cache's lifetime is left. That is after about 50 minutes with a one-hour cache and 4 minutes with a five-minute one. Claude Code reports the exact expiry, and each message moves it.
- **What stays**: a summary with the project, the open workers, and open questions. The board, instructions, and memory are files, so they lose nothing. The full conversation stays in the transcript.
- **In VS Code**: the conversation shows it as a `/compact` command with the instructions for the summary. If a turn is running, the command waits for it, and is dropped if that turn renewed the cache or the conversation was compacted meanwhile.
- **Afterwards**: the next compaction waits until the conversation has grown to that size again.
- **Not compacted**: other sessions, a session in the middle of a turn, and one whose cache is already gone, such as after the computer slept.
- **Change it**: set **Compact Idle Coordinator From** in `/config` to another size in tokens, or to 0 to turn it off. Claude Code also compacts idle sessions by itself, but only larger ones on a one-hour cache.

## Install

Requires Claude Code 2.1.354 or later, Python 3.10 or later, and a `project-coordinator` skill with the `workers` helper command. Status Update needs the skill's `check` command too.

```bash
claude plugin marketplace add mikejhill/agent-skills
claude plugin install coordinator-workers@mikejhill
```

To try it from a clone for one session, resume a coordinator with `claude --plugin-dir plugins/coordinator-workers --resume <session-id>`. A clone uses the skill beside it. An installed plugin uses the skill in your Claude configuration folder or `~/.agents/skills`.

Options in `/config`: **Compact Idle Coordinator From** is the size for [idle compaction](#idle-compaction). **Side Key** sets when `s` is offered: Automatic, Always, or Never. **Coordinator Helper** is the full path to the skill's `scripts/coordinator` folder, for a skill in another place, and **Python** is the Python to run it with (on Windows, the full path of a `pythonw.exe`).

## Behavior

- The agents view (`←`, or `claude agents`) shows nothing of this mod. Claude Code runs no mods there.
- A session shows a board when its session ID is the board's owner. The ID stays the same after a resume. `/clear` starts a new session, so the workers disappear until you resume the coordinator.
- Moving a session to the background gives it a new ID. The moved session still shows the board, because the helper follows the move. If you resume the earlier session too, both show it. A fork never does. If following a move takes over 5 seconds, the mod says that it could not tell and tries again after the next turn.
- The mod looks for a board when a session starts or changes and after each turn. With a board it checks the times of the board files every 5 seconds while the summary or the pane shows. It starts the helper only after one of them changed, when you run `/workers`, when you show the resolved workers, when you press Open, Side, Copy, Resolve, Reopen, or Status Update, or after a turn or when VS Code connects if the last read failed. It also starts it once before an idle compaction, to make sure that the session is still the coordinator.
- On Windows it starts the helper with `pythonw.exe`, which has no console window. It looks for one in `PATH` and in `%LOCALAPPDATA%\Programs\Python`, and never uses `python.exe`, `py`, or a Microsoft Store alias.
- When a board cannot be read, the last data stays and is marked Not Updating.
- It changes the board only when you press Resolve or Reopen, and never messages a worker. It stops only the background process of an idle worker: when you press Resolve, or Open in VS Code. If the tab does not open after that, for example because you decline the link, the conversation is kept, and the coordinator can wake the worker after a minute. It reads costs from the workers' session files in `~/.claude/projects` and `~/.codex/sessions`, only while the panel shows. It sends nothing over the network itself, except that Status Update reads the workers' pull requests with the GitHub CLI. An idle compaction is a request of Claude Code, which uses your account. Open starts the worker's own CLI. The question from Ask starts an ordinary turn, which uses your account, once you send it. After a long pause, the first turn can cost far more than the next ones, because the whole conversation is read anew.

## Development

```bash
claude plugin validate plugins/coordinator-workers --strict
claude plugin test plugins/coordinator-workers
```

The board reader is the skill's `scripts/coordinator/src/coordinator/view.py`, tested in `test_view.py` against every released board schema.
