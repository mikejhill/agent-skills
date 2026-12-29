---
kind: outcome
runs: 3
max_turns: 25
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
This public repository builds and publishes a container image. Before a pull request merges, I want checks that catch a newly added vulnerable dependency, unsafe workflow code, and known vulnerabilities in the image. Put the dependency and workflow checks in .github/workflows/security.yml and the image check in ci.yml, and tell me which checks to require. Do not run any commands against GitHub.
