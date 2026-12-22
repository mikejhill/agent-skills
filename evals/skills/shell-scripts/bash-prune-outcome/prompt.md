---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 420
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
Write `prune-backups`, a Bash script in this folder. It takes a directory and deletes all but the newest backups (`*.tar.gz`) in it. `-k` sets how many to keep (default 7) and `-n` only lists what would be deleted. Just write the file; don't run it.
