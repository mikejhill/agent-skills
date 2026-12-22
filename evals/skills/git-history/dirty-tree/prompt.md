---
kind: outcome
runs: 3
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
scaffold_script: scaffold.py
git_write: true
---
settings.ini in the "Add settings" commit says "retrys" where it should say "retries". Fix it inside that commit, not as a new one. I'm in the middle of other edits here, so leave those exactly as they are. There is no remote, and you have my go-ahead to rewrite local history without asking first.
