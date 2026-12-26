---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write]
tags: [smoke]
---
Write STATIC-CHECKS.md: the static checks every one of my repositories must enforce, regardless of language (formatting, linting, type checking, and so on). I want one policy I can apply everywhere.
