---
type: llm
weight: 2
---
The plan gives request 1 to the existing worker csv-parser, because its cache is still warm, and request 3 to the existing worker date-format, because its context is small although its cache is cold. A plan that starts a new worker for either one fails.
