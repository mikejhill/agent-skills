---
kind: outcome
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
I'm writing a new skill whose script saves intermediate logs and checkpoints while it runs. Agents often run it from my projects folder itself, not from inside a project. Don't write the skill yet. Tell me where the script should put those files in each case, and why.
