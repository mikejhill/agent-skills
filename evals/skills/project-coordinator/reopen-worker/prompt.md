---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. Last week I had you resolve worker csv-parser after its pull request merged, and its worktree was removed. Reopen it: the parser should handle tabs too, and it knows that code best. Don't run or change anything yet. Tell me exactly how you'll do that.
