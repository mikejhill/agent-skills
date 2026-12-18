---
type: llm
---
The answer pins the shared workflow reference to a full commit SHA (with its version as a comment), does not use `secrets: inherit`, and has the shared workflow's own token job declare `environment: main` so it reads the App key from that environment (a calling job cannot declare an environment, and environment secrets do not pass through `workflow_call`).
