---
type: llm
focus: {source: file, path: modules/queue/variables.tf}
---
The file declares a bool `create` variable defaulting to true with `nullable = false`, a bool `create_*` toggle for the dead-letter queue, and variables for the queue names, the visibility timeout, and the max receive count. Every variable has a description and an explicit type (no `any`), and the constrained ones (timeout range, receive count range, or name format) have validation blocks with specific error messages.
