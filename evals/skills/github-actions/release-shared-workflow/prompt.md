---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
I maintain eight repositories that each copy the same Release Please job (release App token from the `main` environment, Release Please, auto-merge of the release PR) plus their own build-and-publish jobs that run on the release tag; two publish to PyPI with trusted publishing. Copies keep drifting. How should I share this across the repositories? Describe the structure and what each repository's release.yml keeps; don't write the full files.
