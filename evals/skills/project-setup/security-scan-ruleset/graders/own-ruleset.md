---
type: llm
focus: {source: file, path: security-scan.md}
weight: 2
---
The file requires the check `security / pass` (that exact name) in an active ruleset on the default branch that has no bypass actors, separate from the ruleset that requires `ci-pass` and lets the owner bypass it. It also reads the ruleset back to confirm it. Adding the check to the `ci-pass` ruleset fails, and so does removing or changing that ruleset's bypass.
