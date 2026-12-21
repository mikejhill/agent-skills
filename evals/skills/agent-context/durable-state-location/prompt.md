---
kind: outcome
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
I'm writing a new skill whose script keeps two kinds of per-user data: a download cache it can rebuild at any time, and a decision log the user would lose if it were deleted. Don't write the skill yet. Tell me where the script should keep each one on Windows, macOS, and Linux, and why.
