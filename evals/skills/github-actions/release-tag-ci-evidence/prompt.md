---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
We release with Release Please. Merging the release PR tags the merge commit, and the tag's run of release.yml calls our whole ci.yml again before it builds and publishes to PyPI. That is the third full CI run for the same code: the release PR, the push to main, and the tag. Can we drop one without ever publishing untested code? Say which run the release should rely on, how release.yml should enforce that, and what ci.yml needs for it to be reliable. Do not edit files.
