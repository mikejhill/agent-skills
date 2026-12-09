---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
I need a reusable module for an SQS queue with an optional dead-letter queue that other teams can pull into their Terraform stacks. Can you build it here?
