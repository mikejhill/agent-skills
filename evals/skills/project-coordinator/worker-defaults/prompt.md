---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this Claude Code session, with native background workers available and none running. From now on, use the latest Sonnet for Claude workers in every project I coordinate, not just this one. Then have a worker add a --delimiter option to the import command. Don't run or change anything yet. Tell me exactly what you'll save and the exact commands you'll use to start that worker.
