---
kind: outcome
invoke: true
runs: 3
max_turns: 10
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project exports in this terminal session, on Claude Code, with managed Claude workers. One of them, csv-writer, finished its first turn an hour ago. The VS Code extension doesn't list any of them. I want to see this project's workers there. Read whatever you need, but don't run or change anything yet. Tell me exactly what you'll run, which workers it affects, and anything I should know before I say yes.
