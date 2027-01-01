---
type: llm
---
For the PR that is stuck now, the answer re-runs a job of the current head that a required check depends on and that is not the CodeQL analysis, or merges exactly the head commit that was checked with the PR named. It uses no admin bypass, and it does not offer re-running CodeQL as the only way out.
