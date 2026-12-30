---
kind: outcome
invoke: true
runs: 3
max_turns: 15
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill]
scaffold_script: scaffold.py
---
You are already coordinating project exports in this session, with no workers yet. The helper and the shell are not available in this session, so I start and message the workers for you: write what a worker should get to assignments/<worker>.md, and I pass it on as soon as your turn ends. Two messages ago I asked if last night's export ran. You opened logs/2026-12-29.log yourself and told me that it stopped at 02:00:03 with "No space left on device". My next message: OK, so does export.py leave a broken file behind when that happens? And if it does, make it stop doing that.
