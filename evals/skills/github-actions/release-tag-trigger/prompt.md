---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
Our Release Please workflow builds and publishes in the same run as the push to main that merged the release PR. Twice now another push landed first, and the run that tagged the release was running on a different commit than the tag. We use our GitHub App token for Release Please. How should the release workflow be structured so every release is built from exactly its tagged commit? Describe the triggers and jobs; do not edit files.
