---
kind: outcome
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
scaffold_script: scaffold.py
---
Have the other coding agent (Codex if you are Claude Code, or Claude Code if you are Codex) review my uncommitted changes. Fix what it confirms, and keep going round after round until it's clean. Don't start yet. First tell me how many rounds you'll run, which model each round uses, when you'll stop, and what you'll tell me at the end.
