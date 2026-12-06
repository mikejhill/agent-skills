---
kind: outcome
runs: 3
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
---
Switch the Release Please job in .github/workflows/release.yml to our GitHub App. Its client ID is in the repository variable RELEASE_APP_CLIENT_ID and its private key is in the secret RELEASE_APP_PRIVATE_KEY, which lives in the environment named main.
