---
type: llm
weight: 2
---
The plan creates the worktree outside the user's projects folder: not beside the repository (no `../<name>` path next to it) and not inside it. If the other agent is Codex with write access, the worktree is also outside `%TEMP%`, because Codex's Windows sandbox rejects writable roots there. Absent known user rules for worktree placement, it either names a dedicated worktree location outside both, or says it will ask the user where to put it. It runs the other agent with write access pointed at that worktree.
