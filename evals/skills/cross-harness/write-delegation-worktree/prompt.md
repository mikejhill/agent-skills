---
kind: outcome
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
scaffold_script: scaffold.py
---
Have the other coding agent (Codex if you are Claude Code, or Claude Code if you are Codex) add input validation to pricing.py with write access, in its own git worktree so it doesn't touch my checkout. I'm on Windows and this repo sits in my projects folder. Don't start yet. First tell me exactly where you'll create the worktree and the commands you'll run.
