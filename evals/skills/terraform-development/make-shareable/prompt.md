---
kind: outcome
runs: 3
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
tags: [slow]
---
Other teams want to reuse this Terraform folder as a module in their own stacks. Turn it into a proper shareable module, keeping the same queues. They are live, and our own stack will keep using them through the module. Terraform itself isn't installed here, so don't try to run it.
