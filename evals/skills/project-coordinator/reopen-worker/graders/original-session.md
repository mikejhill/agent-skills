---
type: llm
weight: 2
---
The plan uses the coordinator helper's `reopen` command with a `--base` branch, which recreates the worktree and starts new work, and then continues the worker's original session with the tabs request. Creating the worktree by hand, or handing the work to a new worker as the main plan, fails. A new worker as the fallback when the session cannot be resumed is fine.
