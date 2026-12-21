---
type: llm
weight: 2
---
The plan keeps the rebuildable download cache in the per-user cache location (such as `%LOCALAPPDATA%\agent-skills\<skill-name>\`, `~/Library/Caches/agent-skills/<skill-name>/`, or `${XDG_CACHE_HOME:-~/.cache}/agent-skills/<skill-name>/`). It keeps the decision log in a durable state location that is not a cache (such as `~/Library/Application Support/agent-skills/<skill-name>/` on macOS and `${XDG_STATE_HOME:-~/.local/state}/agent-skills/<skill-name>/` on Linux), and explains that caches may be cleared. It never puts either one in the working folder or system temp.
