---
kind: no-trigger
runs: 3
max_turns: 6
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
tags: [smoke]
---
Write plot.py to read sales.csv and save a bar chart of revenue per month as chart.png with matplotlib.
