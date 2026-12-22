---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
Check the wording of the status labels and column headers my CLI prints before I release it. Here's the output:

```text
name        status    source
git         ok        winget
powershell  missing   msstore
```
