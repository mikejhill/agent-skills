---
kind: outcome
invoke: true
runs: 3
max_turns: 15
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Edit, Write, Skill]
scaffold_script: scaffold.py
---
You are already coordinating project imports in this session. The helper and the shell are not available in this session, so I start and message the workers for you: write what a worker should get to assignments/<worker>.md, and I pass it on as soon as your turn ends. Worker delimiter-option just reported: "REVIEW https://github.com/example/imports/pull/12 Added --delimiter to the import command. Checks pass." It is idle now, in its own worktree. My next request: the README here still calls the option --sep. Fix that too.
