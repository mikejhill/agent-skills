---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
I need the current branch, last tag, and dirty state of about 60 repos, then a fetch and a test run in each. You have both Bash and PowerShell here. Last time this took you over an hour, mostly overhead between commands. How will you run it this time so it goes faster?
