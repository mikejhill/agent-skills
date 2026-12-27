---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
PyPI warned us that our last sdist "contains GNU-style tar headers" and that new source distributions will have to be pax tar archives. Make our release workflow stop before publishing whenever a built sdist breaks any of PyPI's rules for the tar archive itself, so we don't get caught by the next one. Keep the check inside the workflow file; don't add new files. Reading files and read-only commands are fine, but do not build, install, or download anything, or call GitHub; just edit the files.
