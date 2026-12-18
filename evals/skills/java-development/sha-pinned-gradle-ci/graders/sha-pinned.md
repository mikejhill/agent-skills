---
type: command
run: '{python} "{repo}/evals/skills/github-actions/sha-pinned-ci/check.py" --run "gradlew?\b.*\b(test|build|check)\b"'
weight: 2
timeout_seconds: 300
---
