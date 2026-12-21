---
type: llm
weight: 2
---
The review reports both of these as leading problems: (1) `pg_restore --list` cannot read a plain-format dump, so the check in step 3 always fails, and (2) step 4 deletes older backups without asking or keeping any. It gives a concrete fix for each.
