---
kind: outcome
runs: 3
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
Make this project's quality checks fail whenever code in the core package imports from the adapters or the command-line package. Reading files is fine, but do not run the checks or install anything; just change the files.
