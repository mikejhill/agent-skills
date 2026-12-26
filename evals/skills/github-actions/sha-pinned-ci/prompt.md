---
kind: outcome
runs: 3
max_turns: 30
timeout_seconds: 900
network: true
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
---
Add a CI workflow that runs pytest on every pull request and on pushes to main.
