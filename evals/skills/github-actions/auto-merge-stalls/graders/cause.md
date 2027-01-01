---
type: llm
---
The answer names the timing between code scanning and auto-merge as the likely cause: when the last required check ends at about the same time as the CodeQL analysis, GitHub misses the moment when the PR becomes mergeable, and nothing makes it look again.
