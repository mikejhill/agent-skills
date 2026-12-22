---
kind: outcome
runs: 3
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
scaffold_script: scaffold.py
git_write: true
---
Squash the three WIP commits on this branch into one commit with the message "Add app".
