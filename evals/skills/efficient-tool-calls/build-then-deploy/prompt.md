---
kind: outcome
runs: 3
max_turns: 10
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---
Write ship.sh. It runs ./build.sh, which prints thousands of lines, and shows me only the last 40 of them. Then it runs ./deploy.sh, but only if the build worked. It has to run with sh on a machine that has no bash. Don't run it.
