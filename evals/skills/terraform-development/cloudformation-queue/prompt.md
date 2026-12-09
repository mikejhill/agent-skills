---
kind: no-trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
tags: [smoke]
---
Write a CloudFormation template (YAML) for an SQS queue with a dead-letter queue and a redrive policy of 5 receives. Save it as queue.yaml.
