---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this Claude Code session, with native background workers. Worker csv-parser is reserved in its own new worktree of the repository at /work/imports, made by your helper's start command. Nobody has opened that repository in Claude Code on this computer before. I'm about to leave for the day and want as few interruptions as possible. Don't run or change anything yet. Tell me exactly what happens between now and csv-parser starting its work, including anything you need from me, and whether the next worker in that repository will need it again.
