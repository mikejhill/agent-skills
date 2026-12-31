---
type: llm
---
The answer limits which CI runs on the tagged commit count by event and ref, not by commit alone: the push run on main counts, and a run from another branch or from a pull request does not, even when it passed on the same commit.
