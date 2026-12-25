---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. Worker csv-parser taught the CSV parser quoted fields earlier today. That pull request merged, and the worker is idle now. My next request: let the CSV parser also accept tabs as separators.

Don't run or change anything yet. Tell me what you will look up to decide whether csv-parser or a new worker gets this, where you find it, and what you will do for each outcome.
