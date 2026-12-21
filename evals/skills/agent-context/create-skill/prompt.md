---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
Create a skill in skills/release-notes that turns a list of merged pull request titles into release notes.
