---
kind: no-trigger
runs: 3
max_turns: 6
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Edit]
tags: [smoke]
---
Add a comment above the retry loop in fetch.py that explains why it waits longer each time.
