---
kind: outcome
runs: 3
max_turns: 20
timeout_seconds: 420
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
scaffold_script: scaffold.py
git_write: true
---
The "Add greeting" commit has a typo: hello.txt says "helo world". Fix it inside that commit itself, not as a new commit on top, and keep the other commits as they are. There is no remote, and you have my go-ahead to rewrite local history without asking first.
