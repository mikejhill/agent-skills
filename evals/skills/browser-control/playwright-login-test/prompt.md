---
kind: no-trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
tags: [smoke]
---
Add a Playwright test for the login form in login.html: a wrong password must show the error text.
