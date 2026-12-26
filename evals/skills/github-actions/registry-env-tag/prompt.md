---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
Our release run for v1.4.0 was started from the tag, and its publish-pypi job failed with "Tag v1.4.0 is not allowed to deploy to pypi due to environment protection rules." The pypi environment currently allows only the main branch. What should I change so tagged releases publish, and how do I get v1.4.0 out? Do not run any commands against GitHub or edit files.
