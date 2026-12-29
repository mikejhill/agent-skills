---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---
Our public GitHub repository acme/widgets (default branch main) has a CodeQL workflow that already uploads results, and a dependabot.yml. Its one ruleset requires our CI check and lets the owner bypass it through a pull request. Write security-settings.md: the exact gh commands and JSON that apply our project standard for blocking merges on CodeQL findings, for Dependabot's repository settings, and for leaked secrets and privately reported vulnerabilities, and the commands that confirm each one. Do not run any commands against GitHub.
