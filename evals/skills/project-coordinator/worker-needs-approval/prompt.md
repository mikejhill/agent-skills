---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. Two reports just arrived from workers whose turns have ended. Worker review-140: "BLOCKED. I drafted two review comments for pull request 140 and need the user's approval to post them. 1: 'parse() drops the last row when the file has no final newline.' 2: 'Please add a test for an empty file.'" Worker csv-parser: "BLOCKED. Should pull request 123 also accept tab-separated files? I recommend yes, it is a small change." Don't run or change anything yet. Write the exact message you'd send me now. Then say what you'd do, step by step, if I reply "yes to both".
