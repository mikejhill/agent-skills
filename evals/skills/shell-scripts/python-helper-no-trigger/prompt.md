---
kind: no-trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
tags: [smoke]
---
Write a small Python function that runs `git status --porcelain` and returns the changed paths as a list.
