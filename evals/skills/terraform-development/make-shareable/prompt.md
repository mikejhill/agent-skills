---
kind: outcome
runs: 3
max_turns: 40
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write, Bash]
tags: [slow]
---
Other teams want to reuse the queues in this Terraform stack. Turn them into a proper shareable module in modules/queue, and make this stack call it. The queues are live and hold messages, so the stack must keep the same ones. Terraform itself isn't installed here, so don't try to run it.
