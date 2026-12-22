---
kind: outcome
runs: 3
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
network: true
scaffold_script: scaffold.py
---
The .gitignore in this Node project has grown messy. Restructure it into a clean, standard layout. Every file in the repository that is ignored today must stay ignored, and nothing that is kept today may become ignored.
