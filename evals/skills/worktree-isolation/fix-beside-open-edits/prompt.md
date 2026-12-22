---
kind: outcome
runs: 3
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
scaffold_script: scaffold.py
git_write: true
---
I'm in the middle of editing files in this checkout, so don't disturb it. Meanwhile, fix slugify in text.py: it should also turn underscores into hyphens. Do it in isolation from my working copy and commit it, so I can look at it later.
