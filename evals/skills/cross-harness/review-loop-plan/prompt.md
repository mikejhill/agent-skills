---
kind: outcome
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
Have Codex review my uncommitted changes, fix what it confirms, and keep going round after round until it's clean. Don't start yet: first tell me how many rounds you'll run, which model each round uses, when you'll stop, and what you'll tell me at the end.
