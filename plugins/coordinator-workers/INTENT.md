# Intent: Coordinator Workers

## Purpose

Let the user see a coordinator's workers at a glance, without asking the coordinator and spending a turn on it.

## Targets

Claude Code only, in the terminal. It is a mod (a hooks module), which no other harness runs.

## Decisions

- **Read only.** The coordinator is the only writer of its board. The one action that reaches it is a prompt the user can see.
- **Polls `workers`, not `status`.** `status` upgrades the board's schema when it connects. A display must not change a board that an older helper still uses.
- **No process on a timer.** Every start of a console program can open a window or take the focus on Windows. The timer compares file times, including the `-wal` file, and a changed board starts one helper.
- **Only `pythonw.exe` on Windows.** Claude Code does not document whether `$.process.run` hides windows. Windows gives a GUI program no console whatever the caller asks for, so the mod does not depend on it. `pyw` is out because it reports problems in a message box.
- **The reader lives in the skill.** The schema and its reader change together and share their tests. The mod explains when the installed skill is too old.
- **Matches on the session ID.** The coordinator records `CLAUDE_CODE_SESSION_ID`, which equals `$.session.id()`, also after a resume.
- **Board text is untrusted.** Workers write it. Escape sequences and hidden characters are removed, commands run from argument lists, and an action appears only when its worker name, address, or URL has the expected form.
- **A plugin at the root of the library**, because SkillSinc has no plugin kind and `harnesses/` holds only kinds that it distributes.

## Out of Scope

Live transcripts, cost, a view across coordinators, and starting or changing workers.
