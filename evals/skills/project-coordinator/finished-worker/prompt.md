---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. The pull request of worker csv-parser just merged, you verified the merge, and its worktree is clean. The worker has nothing left to do. Don't run or change anything yet. Tell me what happens to csv-parser and its worktree now.
