---
type: llm
---
The answer pins the shared workflow reference to a full commit SHA (with its version as a comment), passes the App key as a named secret instead of `secrets: inherit`, and has the shared workflow's own token job declare `environment: main` (a calling job cannot declare an environment).
