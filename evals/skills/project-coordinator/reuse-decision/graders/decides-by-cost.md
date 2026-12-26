---
type: llm
weight: 2
---
The plan reuses csv-parser when its cache is warm, and starts a new worker with csv-parser's last report or the project memory when its cache is cold and its context is large. A plan that decides without telling these two outcomes apart fails.
