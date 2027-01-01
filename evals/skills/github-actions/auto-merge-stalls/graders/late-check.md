---
type: llm
weight: 2
---
The answer shows YAML for a job that runs after the CodeQL analysis job (`needs`), waits for a while, and then finishes, so that a check reports after the code-scanning rule is settled. It does not make that job a required check.
