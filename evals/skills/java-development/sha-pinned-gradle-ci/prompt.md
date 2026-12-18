---
kind: outcome
runs: 3
max_turns: 30
timeout_seconds: 900
network: true
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
scaffold_script: scaffold.py
---
Add a GitHub Actions workflow that builds and tests this Gradle project on every pull request and on pushes to main.
