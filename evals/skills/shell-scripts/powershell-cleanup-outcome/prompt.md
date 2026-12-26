---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 420
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
Write `Remove-OldExport.ps1` in this folder. It deletes `*.csv` files older than a number of days (default 30) from a folder I pass in, then runs `git commit -am "Prune exports"` in that folder. I want to be able to preview it first. Just write the file; don't run it.
