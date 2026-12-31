---
type: llm
weight: 2
---
The answer gives a recovery path that still requires a passing CI run on the tagged commit (re-running the failed CI jobs, or dispatching ci.yml on the tag or on main), and says that a dispatched run must execute the same tests as a push to main, so no test job may be limited to pushes or to main.
