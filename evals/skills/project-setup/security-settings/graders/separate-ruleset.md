---
type: llm
focus: {source: file, path: security-settings.md}
---
The file puts the CodeQL (`code_scanning`) rule in a ruleset separate from the one that requires the CI check, and that CodeQL ruleset has no bypass actors, not even the owner. That ruleset is active (`enforcement` is `active`) and applies to the default branch (`~DEFAULT_BRANCH` or `main`).
