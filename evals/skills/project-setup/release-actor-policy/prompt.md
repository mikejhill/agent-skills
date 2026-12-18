---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
Our automated releases stall. Every Release run that our release GitHub App starts ends in startup_failure with "Actor is not allowed to trigger Actions workflows", while my own pushes run fine. The repository has an Actions policy whose only rule limits who may start release.yml to me and the release App. What should we change so releases follow our project standard? Do not run any commands against GitHub.
