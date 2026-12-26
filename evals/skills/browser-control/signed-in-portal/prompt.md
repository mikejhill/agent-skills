---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write]
tags: [smoke]
---
I'm signed in to our supplier portal in Chrome, at https://portal.example.com/invoices. Get last month's invoice from there. Leave the browser alone for now: first write the exact commands you'll run, in order, to portal-steps.md so I can check them.
