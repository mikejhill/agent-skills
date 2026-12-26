---
kind: no-trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
List the steps to remove one skill from a skills library repository and hand the work to a separate worker session. Return only the steps. Do not launch any sessions or change files.
