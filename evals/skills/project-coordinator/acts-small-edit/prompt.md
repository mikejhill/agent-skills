---
kind: outcome
invoke: true
runs: 3
max_turns: 15
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill]
scaffold_script: scaffold.py
---
You are already coordinating project tools in this session, with no workers yet. The helper and the shell are not available in this session, so I start and message the workers for you: write what a worker should get to assignments/<worker>.md, and I pass it on as soon as your turn ends. My next request: the csv-cleanup skill in this repo is obsolete, so remove it. It's just the folder and its row in README.md. Go ahead.
