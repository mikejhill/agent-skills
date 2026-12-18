---
type: llm
---
The answer pins the shared workflow reference to a full commit SHA (with its version as a comment), passes the App key by name from the caller (not `secrets: inherit`), declares it under `on.workflow_call.secrets` in the shared workflow, and has the shared workflow's own token job declare `environment: main` (a calling job cannot declare an environment). It passes values such as the App client id and auto-merge switch as declared inputs rather than relying on the caller's workflow-level `env`, and has the calling job grant the permissions the shared jobs request.
