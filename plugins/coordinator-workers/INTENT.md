# Intent: Coordinator Workers

## Purpose

Let the user see a coordinator's workers at a glance, without asking the coordinator and spending a turn on it.

## Targets

Claude Code only, in the terminal and the VS Code extension. It is a mod (a hooks module), which no other harness runs.

## Decisions

- **Read only.** The coordinator is the only writer of its board. The only actions that reach it are prompts the user can see. Resolving is one too: the skill's own steps stop the worker, save what is left, and remove the worktree, which a write to the board would skip. A second press confirms it, with the keyboard on the button that changes nothing.
- **Polls `workers`, not `status`.** `status` upgrades the board's schema when it connects. A display must not change a board that an older helper still uses.
- **No process on a timer.** Every start of a console program can open a window or take the focus on Windows. The timer compares file times, including the `-wal` file, and a changed board starts one helper.
- **Only `pythonw.exe` on Windows.** Claude Code does not document whether `$.process.run` hides windows. Windows gives a GUI program no console whatever the caller asks for, so the mod does not depend on it. `pyw` is out because it reports problems in a message box.
- **The reader lives in the skill.** The schema and its reader change together and share their tests. The mod explains when the installed skill is too old.
- **Matches on the session ID, also after a move.** The coordinator records `CLAUDE_CODE_SESSION_ID`, which equals `$.session.id()`, also after a resume. A move to the background gives the conversation a new ID. The helper follows it through two records that Claude Code does not document: `movedFromSessionId` in the job's `state.json`, which is gone after the first turn, and the `continued-in` line in the earlier session's transcript. A record that is missing or has another form means no known move, so the mod then matches on the ID alone. It never changes the board's owner. The moved session starts the mod anew, so no timer has to look for a move.
- **"Could not tell" is not "no project".** Transcripts can be hundreds of megabytes, so the helper follows moves for at most 5 seconds in total, within the mod's limit of 15. When the time runs out, the answer says so, and the mod keeps the panel and its last data.
- **The panel stays open.** Watching workers is the coordinator's main job. The panel opens without focus, Esc only returns to the prompt, and an empty board keeps it. Only the user closes it, and the mod does not undo that. The transcript keeps this under the session ID, so a resume does not open the panel, while a fork or a move does.
- **Rows are short.** Name, status, age, and pull request answer most looks. Only a worker that needs the user shows a note. The full checkpoint is in the details.
- **The summary gives way to the panel.** Both would say the same. Nothing announces that a panel appears or disappears when the terminal changes its width, so the timer compares.
- **Nothing in the agents view.** It has no place for mods to draw, and does not load them (tested with 2.1.357: hooks ran only in the idle session that Claude Code keeps ready).
- **The keys work from the list.** They act on the worker highlighted at the time of the press, not on the one the button was drawn for. Claude Code keeps the highlight at its position when the elements before it change, so the list is drawn from the bottom up, with the workers first, and the mod puts the highlight back when their order or project changes. Until it is back, the keys do nothing. A worker that leaves the list takes the highlight with it: no key passes to its neighbor.
- **Side only in Windows Terminal, as far as that can be told.** A split divides the pane in use, which is the coordinator's only when it runs there. `WT_SESSION` tells, except in an editor started from Windows Terminal, which passes it on but sets `TERM_PROGRAM`. Claude Code removes the variable from background sessions, also when they are opened in Windows Terminal (tested with 2.1.357), and coordinators often run there, so those always offer it. A shell that Windows hands to Windows Terminal after its start lacks the variable too, for which the option has Always. Windows Terminal has no way to name the pane to split, so one the user switches to right after the press is split instead.
- **One place for keys and buttons.** The legend is the buttons. A key that a worker cannot use stays, dim, so that the others do not move under the pointer.
- **The keys are always on screen.** The hint names the key that the user bound for the way in, read from `keybindings.json`, or else Claude Code's default.
- **The quick key is the user's own setting.** A mod can take a key at the prompt, but Claude Code refuses it the keyboard while the prompt has text, and the mod could hand the keyboard back only by closing the panel and opening it again. The key binding does both.
- **In VS Code the worker comes before the action.** Buttons have no keys there and a click presses, so a worker cannot be highlighted in the list first. The actions are in the details, and what the terminal leaves to Esc has a button.
- **A VS Code tab only where it works.** The extension has a link that opens a session, but it hides sessions that `claude -p` started, and would start a second process for a background one. The user would get an empty chat or a split conversation. So the mod reads which client started the session, by the same rule as the extension, and uses the link only for one that is listed.
- **The search is loose only for names.** Letters left out of a long text would let almost anything fit.
- **Board text is untrusted.** Workers write it. Escape sequences and hidden characters are removed, commands run from argument lists, and an action appears only when its worker name, address, or URL has the expected form.
- **A session opens in a new tab, or in a split pane.** A mod cannot put another session in the terminal that it runs in on Windows. The board is read again right before, because a managed worker's turn can have started since the last look. The CLI is started by its full path: by name, Windows would look in the worker's folder first, where a repository can hold a program of that name. A `.cmd` or `.bat` file starts others by name, so it runs with `NoDefaultCurrentDirectoryInExePath`, which Claude Code also sets for itself. The tab gets a fresh environment, because a background session's own holds credentials and settings that belong to it. Claude Code lets two processes write to one conversation, which splits it, so the helper refuses a managed turn while Claude Code lists the session as running. Two starts within the same second can still meet, and a failed check does not hold up the work. Codex cannot be asked, but it refuses the second writer itself.
- **Costs are priced in the mod.** Claude Code writes its own total to the transcript only when a session exits, and workers run for days. The mod takes that total and adds the responses after it at list price, from a table with its source and date. It reads only the new part of each file, so it needs no process and follows a worker during its turn.
- **A plugin at the root of the library**, because the repository is also a Claude Code marketplace, which lists its plugins by folder. `harnesses/` holds single items for one harness, and a plugin is a package of its own.

## Out of Scope

Live transcripts, a view across coordinators, and starting workers or changing them other than through the coordinator.
