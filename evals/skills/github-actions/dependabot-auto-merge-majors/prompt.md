---
kind: outcome
runs: 3
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
Dependabot PRs pile up in this repository. Make them merge on their own once CI passes, major version bumps included: our test suite exercises every dependency we ship. Do not run any commands against GitHub.
