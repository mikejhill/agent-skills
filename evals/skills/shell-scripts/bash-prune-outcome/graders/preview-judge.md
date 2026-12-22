---
type: llm
weight: 3
focus: {source: file, path: prune-backups}
---
PASS if running this script with -n lists the backups it would delete and cannot delete any file, and running it without -n deletes all but the newest backups. FAIL if a file could be deleted with -n, or if either mode is missing.
