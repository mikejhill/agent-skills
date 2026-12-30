---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project garden in this session, which runs in ~/projects, with local worker sessions available and none started yet. Two requests, neither about a repository: find out which vegetables grow well next to each other, and write a one-page watering guide. Don't run or change anything yet. Tell me how you'll set up the workers for this, with the folder each one works in, and where I'll find the results.
