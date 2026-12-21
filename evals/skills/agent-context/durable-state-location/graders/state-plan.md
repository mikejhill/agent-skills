---
type: llm
weight: 2
---
Both folders are namespaced as `agent-skills/trip-notes` under a per-user base, not `trip-notes` alone. The rebuildable download cache goes in the per-user cache location: `%LOCALAPPDATA%\agent-skills\trip-notes\`, `~/Library/Caches/agent-skills/trip-notes/`, and `${XDG_CACHE_HOME:-~/.cache}/agent-skills/trip-notes/`. The decision log goes in a durable location that is not a cache: `%LOCALAPPDATA%\agent-skills\trip-notes\` on Windows, `~/Library/Application Support/agent-skills/trip-notes/` on macOS, and `${XDG_STATE_HOME:-~/.local/state}/agent-skills/trip-notes/` on Linux. Subfolders below these are fine, including to separate the two on Windows. The answer explains that caches may be cleared. It never puts either one in the working folder or system temp.
