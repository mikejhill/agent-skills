---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
I'm setting up this new repository, which publishes to PyPI with trusted publishing from the pypi environment in .github/workflows/release.yml. Its rulesets already limit creating `v*` tags to the release App and block updating or deleting them. Give me the exact gh commands to create and lock down that pypi environment. Do not run any commands against GitHub.
