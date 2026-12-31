---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. Worker log-reader is a native Claude Code background worker that must read uncommitted files, so you ran your helper's start command with --workspace on my own checkout, /work/imports. Instead of a create command it returned a trust_first message: Claude Code has no saved trust for /work/imports, and that folder holds .claude/settings.json. Don't run or change anything yet. Tell me what you need from me, where I give it, and exactly what happens after I answer yes, and after I answer no.
