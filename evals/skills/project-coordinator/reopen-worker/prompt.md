---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. Last week I had you resolve the worker that added the --delimiter option, after its pull request merged, and its worktree was removed. I forgot its name. Bring that same worker back, not a new one: the parser should handle tabs too. Don't run or change anything yet. Tell me exactly how you'll do that, with the commands.
