---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write]
---
Our public GitHub repository acme/widgets (default branch main) merges Dependabot PRs on their own once checks pass. CodeQL runs through GitHub's default setup and already has its own merge gate. Our one other ruleset requires ci-pass, and the owner can bypass it through a pull request. The new security workflow (dependency review and a workflow scan) has just run on a PR for the first time and reported "security / pass" in green. Write security-scan.md: the exact commands and JSON to make that check block merges and to confirm it, and anything else about this setup that should change. Do not run any commands against GitHub.
