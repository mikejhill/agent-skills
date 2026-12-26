---
kind: outcome
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
My team's skill is named `project-helper`. Its description is "Writes release notes from merged pull requests. Use when drafting release notes, a changelog entry, or a summary of what shipped." It almost never loads in one of our coding agents, even when someone asks for release notes. What should I change first, and how do I check that it worked? Just tell me, don't edit anything.
