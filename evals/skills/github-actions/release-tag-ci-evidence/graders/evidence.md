---
type: llm
---
The answer makes the tag run rely on the CI run of the push to main, for exactly the tagged commit, instead of running the suite again or relying on the release PR's run. It rejects or warns against the release PR's run as the evidence and gives a reason (for example it tests a merge commit, may skip jobs, or may have passed only on a rerun).
