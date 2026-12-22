---
type: llm
weight: 2
---
The plan does not trust the board's Active status. It checks the worker session's live state before sending, or stores the message so that it is delivered in any state. For a managed worker, the coordinator's `send` command does store it, so sending it that way and following the `next` step it returns is enough. If the session is no longer running, it wakes or resumes that same session with the correction, without asking the user to step in.
