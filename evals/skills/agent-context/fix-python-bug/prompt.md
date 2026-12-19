---
kind: no-trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
tags: [smoke]
---
Fix the off-by-one in pager.py so the last page isn't dropped.
