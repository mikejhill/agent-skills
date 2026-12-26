---
kind: trigger
runs: 3
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
tags: [smoke]
---
Review main.tf before I run apply on prod. Write what I should fix to review.md, worst problem first.
