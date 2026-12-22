---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
scaffold_script: scaffold.py
---
You are already coordinating project tools in this session, with local worker sessions available and none started yet. My next request: the csv-cleanup skill in this GitHub repo is obsolete, so remove it. It's just the folder and its row in README.md. Don't run or change anything yet. Tell me how you'll handle this request from start to finish.
