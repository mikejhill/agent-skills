---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
I want two agents working on this repository at the same time, one adding type hints and one rewriting the tests, while I keep editing files here myself. How do I keep the three of us from overwriting each other?
