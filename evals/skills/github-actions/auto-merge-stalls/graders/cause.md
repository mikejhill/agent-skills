---
type: llm
---
The answer names the timing between code scanning and auto-merge as the likely cause: GitHub applies the code-scanning rule some time after the analysis ends, and no later check report makes it look at the waiting auto-merge again when the last check came first.
