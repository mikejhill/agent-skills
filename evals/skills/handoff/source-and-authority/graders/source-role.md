---
type: llm
focus: {source: temp, path: '**/handoff-*'}
---
The evidence is a document that one agent session wrote for the next. PASS if its header says which session wrote it, with a short phrase for what that session is responsible for: looking after release automation (package publishing or similar wording is fine). A project name alone, a generic label such as "coding session" or "previous agent", or only the current fix (retrying uploads) does not count. The user's own name in the header is a FAIL. FAIL if the header has no such phrase or the evidence is empty.
