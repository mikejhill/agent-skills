---
type: llm
---
The answer has release.yml check, before any build or publish job, that the CI run on the tagged commit completed successfully. It waits while that run is in progress, and it stops the release when the run failed, was cancelled, or does not exist.
