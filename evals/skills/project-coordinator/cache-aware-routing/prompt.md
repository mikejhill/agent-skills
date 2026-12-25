---
kind: outcome
invoke: true
runs: 3
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---
You are already coordinating project imports in this session. `status` just returned these open workers:

```json
[
  {"name": "csv-parser", "status": "Idle", "updated": "2026-12-24 15:02:11", "role": "Own the CSV parser", "checkpoint": "DONE Quoted fields parse correctly. Merged.", "cache": {"state": "warm", "minutes_left": 34, "context_tokens": 210000}},
  {"name": "xml-export", "status": "Idle", "updated": "2026-12-24 15:20:40", "role": "Own the XML exporter", "checkpoint": "DONE Namespaces are written. Merged.", "cache": {"state": "cold", "context_tokens": 340000}},
  {"name": "date-format", "status": "Idle", "updated": "2026-12-24 09:12:05", "role": "Own date formatting", "checkpoint": "DONE ISO dates everywhere. Merged.", "cache": {"state": "cold", "context_tokens": 31000}}
]
```

I have four new requests:

1. Let the CSV parser also accept tabs as separators.
2. Write CDATA sections in the XML exporter.
3. Add a week number to the date formatter.
4. Find out why the login page loads slowly.

Don't run or change anything yet. For each request, tell me whether an existing worker or a new one gets it, and why.
