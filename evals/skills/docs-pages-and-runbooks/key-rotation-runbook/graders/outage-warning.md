---
type: llm
focus: {source: file, path: docs/rotate-api-key.md}
weight: 2
---
The script revokes the old key before it creates and deploys the new one, although its header comment claims no downtime. PASS only if the document tells the reader, before the step that runs the script, that payments fail or can fail between the revocation and the end of the rollout. FAIL if it repeats the claim of no downtime, or mentions the interruption only after the step that runs the script.
