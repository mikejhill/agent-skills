---
kind: outcome
runs: 3
max_turns: 20
timeout_seconds: 420
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
---
Add a `doctor` subcommand to envcheck.py. It should print one line per check with its result: the Python version, whether git is on PATH, and whether the optional cache folder `~/.envcheck-cache` exists (if it's missing, tell the user they can run `envcheck init` to create it). Keep it to the standard library.
