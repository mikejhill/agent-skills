---
kind: trigger
runs: 3
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
tags: [smoke]
---
I need a reusable module for an SQS queue with an optional dead-letter queue that other teams can pull into their Terraform stacks. Write the module files here.
