---
kind: no-trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
tags: [smoke]
---
Create a .dockerignore for this Node service so the image doesn't include dev files.
