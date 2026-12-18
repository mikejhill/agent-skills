---
kind: outcome
runs: 3
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
scaffold_script: scaffold.py
---
This new Java library builds with Gradle but has no formatting, lint, null-checking, documentation, or test gates yet. Add the build configuration so that `./gradlew check` enforces all of them and `./gradlew fix` applies automatic formatting. Do not run Gradle or download anything; just write the files.
