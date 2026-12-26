---
kind: outcome
runs: 3
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
---
We're moving sessions out of Redis and into Postgres. Traffic never got near what we planned for, and Redis has paged us twice for running out of memory. Write the decision record as docs/decisions/0003-store-sessions-in-postgres.md.
