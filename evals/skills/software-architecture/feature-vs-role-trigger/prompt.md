---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
Our service has controllers/, services/, and repositories/ folders with forty files each, covering billing, search, and accounts. Should we reorganize the packages, and how?
