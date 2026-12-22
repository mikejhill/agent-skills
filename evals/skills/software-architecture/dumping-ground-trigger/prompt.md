---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
Our helpers.go has grown to 2,000 lines, and half the packages import it while it imports the database client. Where should all that code live instead?
