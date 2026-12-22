---
kind: outcome
runs: 3
max_turns: 12
timeout_seconds: 420
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---
Write docs/testing-policy.md for our team: which test rules the build should fail on, and which test runs should stay out of the pull request check. We have services in Go, TypeScript, and Python, so keep it language-neutral. One page at most.
