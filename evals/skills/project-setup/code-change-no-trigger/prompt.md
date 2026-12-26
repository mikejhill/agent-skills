---
kind: no-trigger
runs: 3
max_turns: 6
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Edit]
---
In src/dates.py, make parse_date also accept dates written with slashes, like 2026/12/18, and keep returning a datetime.date.
