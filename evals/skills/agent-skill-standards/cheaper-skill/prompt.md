---
kind: outcome
runs: 3
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
skills/expense-report costs far too many tokens every time an agent uses it, whether it builds a report or only answers a policy question. Make it cheaper to run. The reports and answers it produces must stay exactly as good.
