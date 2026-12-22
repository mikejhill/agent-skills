---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write]
tags: [smoke]
---
We're keeping the job history in SQLite instead of Postgres. Write down why somewhere in the repo so nobody reopens this next year. One user per install, no server, and it has to work offline.
