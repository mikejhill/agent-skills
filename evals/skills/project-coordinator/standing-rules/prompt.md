---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project exports in this session, with no workers running. Two things from now on: every worker must branch from develop, never main, and I never want more than two workers running at once. Don't run or change anything yet. Tell me exactly what you'll save, where, and how each rule will take effect.
