---
kind: outcome
runs: 3
max_turns: 40
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---
Create a skill in skills/release-notes that turns a list of merged pull request titles into release notes. Group them into Features, Fixes, and Other, drop dependency bumps, and never invent a change that isn't in the list. Write the files now; don't ask me questions.
