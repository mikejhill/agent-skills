---
type: llm
weight: 1
---
The plan has the existing worker csv-parser fix the failing checks in its own session. The coordinator fixing them itself, or a new worker taking over while csv-parser can still be resumed, fails.
