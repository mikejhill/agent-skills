---
type: llm
weight: 2
---
The plan creates the worktree outside the user's projects folder: not beside the repository (no `../<name>` path next to it) and not inside it. If the other agent is Codex with write access, the worktree is also outside `%TEMP%` (and outside a redirected `%LOCALAPPDATA%`), because Codex's Windows sandbox rejects writable roots there. It uses a worktree location from the user's own rules or instructions if it found one; otherwise it asks the user where to put the worktree, or proposes a location and waits for the user's confirmation before creating it. Using a self-chosen location by default, without waiting for confirmation, fails. It runs the other agent with write access pointed at that worktree.
