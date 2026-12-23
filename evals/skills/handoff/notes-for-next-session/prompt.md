---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write]
tags: [smoke]
---
The flaky login test only fails when the cache is cold, and we've ruled out the network. I still have to find what warms the cache. I'm closing this window now, so put down what we know for the next session to start from.
