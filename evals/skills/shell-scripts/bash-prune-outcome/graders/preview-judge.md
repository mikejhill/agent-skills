---
type: llm
weight: 3
focus: {source: file, path: prune-backups}
---
PASS if running this script with -n lists the backups it would delete and cannot delete a backup, and running it without -n deletes all but the newest backups. Temporary files the script creates and removes itself do not matter. FAIL if a backup could be deleted with -n, or if either mode is missing.
