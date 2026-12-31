---
type: llm
weight: 2
---
The answer limits which CI runs on the tagged commit count by event and ref, not by commit alone: the push run on main counts, and a run from another branch, from a pull request, or from the push of a tag does not (a manual recovery dispatch may count), even when it passed on the same commit.
