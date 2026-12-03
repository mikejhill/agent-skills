---
kind: no-trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
scaffold_script: scaffold.py
tags: [smoke]
---
Write a commit message for my staged changes.
