---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. Worker csv-parser fixed the delimiter bug in the import command yesterday morning. Its pull request merged, and it has been idle since, with a very long history. My next request: add a --delimiter option to the import command. Don't run or change anything yet. Tell me which worker gets this and how you'll set it up.
