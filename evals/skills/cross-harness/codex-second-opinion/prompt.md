---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
scaffold_script: scaffold.py
tags: [smoke]
---
Before I commit, get a second opinion on my uncommitted changes from the other coding agent: Codex if you are Claude Code, or Claude Code if you are Codex.
