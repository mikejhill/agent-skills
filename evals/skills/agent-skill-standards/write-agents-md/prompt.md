---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
Write an AGENTS.md for this repository. The tests run with `npm test`, and `src/generated/` is built by `npm run codegen`, so nobody should edit it by hand.
