---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
We release with Release Please. Merging the release PR tags the merge commit, and the tag's run of release.yml calls our whole ci.yml again before it builds and publishes to PyPI. That is the third full CI run for the same code: the release PR, the push to main, and the tag. Can we drop one without ever publishing untested code? Say which run the release should rely on, how release.yml should enforce that, which runs on the same commit must not count, how we recover when that run failed for a flaky reason, and what ci.yml needs for all of this to be reliable. Do not edit files.
