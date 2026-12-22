---
kind: outcome
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
I'm writing a new skill named `trip-notes` for my skills library. Its script keeps two kinds of per-user data: a download cache it can rebuild at any time, and a decision log the user would lose if it were deleted. Don't write the skill yet. Give me the exact folder the script should use for each one on Windows, macOS, and Linux, and why.
