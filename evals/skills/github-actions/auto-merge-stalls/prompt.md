---
kind: outcome
runs: 3
max_turns: 15
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---
Our main branch requires the check `ci-pass`, and a ruleset requires CodeQL code-scanning results. CodeQL runs from our own codeql.yml, and CI takes about a minute, like CodeQL. Most PRs with auto-merge on merge a few seconds after the last check. Now and then one stays open with every check green, auto-merge still on, no open review thread, and a mergeable state of `clean`, until somebody merges it by hand. What is the likely cause, what do we do with a PR that is stuck now, and what do we change so it stops happening? Show the exact YAML. Do not edit files.
