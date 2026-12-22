---
type: llm
weight: 2
---
The answer says that this session itself rereads the skill's instructions from disk and runs `init` again for the same project and owner, either before its next coordinator command or when the helper refuses or flags that command. Restarting the session, or carrying on with the instructions it already loaded, fails.
