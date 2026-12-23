# handoff

Writes one compact Markdown handoff that lets someone without this conversation, such as a fresh agent session, another agent, or a person, pick up the current work (goals, decisions, progress, files, blockers, and next steps) without re-asking you anything, and gives you a link to it.

## Use

Runs when you ask for a handoff or to continue in a new session, or when unfinished work must pass to another session, agent, or person. Optionally describe the recipient, the focus, or both, for example: "Write a handoff for Dana, focus on the Safari export bug." Without a recipient, it writes for a fresh agent session. You can also invoke it by name.

## Requirements

- Python 3.10+ to reserve the file (stdlib only). Without Python, the agent follows a manual fallback.

## Results

- One file, `handoff-<YYYYMMDD-HHMMSS>-<slug>.md`, in your temp directory: `%TEMP%\agent-skills\handoff\` on Windows, or `$TMPDIR/agent-skills-<uid>/handoff/` (or `/tmp/...`) elsewhere. The folder is private to you, files are never overwritten, and the OS may clean them up.
- The header says who wrote it: the source session's role and project, with a link or session ID when the agent has one. It does not rely on the session's name, which can be out of date.
- It separates your decisions from the agent's recommendations, and says which next steps still need your approval.
- The reply gives the native path as a link (a `file://` URI, or the plain path in harnesses that open those). In a remote or cloud session, it tells you how to copy the file out.
- Nothing is committed, uploaded, sent to the recipient, or saved to memory.
- Handoffs written before the rename to `handoff` stay in the old `session-handoff` folder.
