---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. The board shows csv-parser as Idle with an open pull request, on which the checks just failed. It shows docs-tidy as Idle for 12 days, without a pull request, with the checkpoint "Read the guides, noted three outdated pages, waiting for direction". Don't run or change anything yet. Tell me exactly what you'll do about this message, which I sent from the workers panel:

Follow up on workers of project "imports". These are stuck or their result is missing, so check their session and pull request and get them going again: csv-parser. Tell me for each of these whether it is finished, no longer relevant, or still needed, and why: docs-tidy. Resolve none of them without my OK.
