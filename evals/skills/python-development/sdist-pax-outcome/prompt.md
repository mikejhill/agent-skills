---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
PyPI emailed us after our last upload: the source distribution "contains GNU-style tar headers", and PyPI will soon require pax tar format for new sdists. Fix this Python project's packaging so the sdists it builds are accepted. Reading files and read-only commands are fine, but do not build, install, or download anything; just change the files.
