---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project exports in this session. Worker date-fix finished its turn ten minutes ago, is idle, and opened pull request 12 for the leap year bug. Worker docs is busy with something unrelated. You just checked pull request 12: the unit test job fails on a one-line typo in dates.py, and a reviewer left one comment asking for a test of 29 February. Don't run or change anything yet. Tell me what you'll do next, until the pull request is finished.
