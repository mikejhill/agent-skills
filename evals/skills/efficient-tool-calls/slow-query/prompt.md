---
kind: no-trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
This function takes 9 seconds on 20,000 rows. Make it faster.

```python
def duplicates(rows):
    out = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a["email"] == b["email"] and a not in out:
                out.append(a)
    return out
```
