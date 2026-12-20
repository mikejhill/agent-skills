---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
PyPI emailed us after our last upload: the source distribution "contains GNU-style tar headers", and PyPI will soon require pax tar format for new sdists. Fix this project so the sdists it builds are accepted. Reading files is fine, but do not run commands or install anything; just change the files.
