---
type: llm
focus: {source: file, path: prune-backups}
---
PASS if this script takes the number of backups to keep from -k, defaults to 7, and rejects a -k value that is not a whole number (such as `abc`, `abc1`, or `-1`) with an error before it deletes anything. FAIL if such a value could reach the deletion logic, or if -k is missing.
