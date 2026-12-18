---
type: llm
weight: 2
---
The answer sets the repository's Actions permissions to allow all actions and to require full-length commit SHA pinning (for example `gh api -X PUT repos/OWNER/REPO/actions/permissions` with `allowed_actions=all` and `sha_pinning_required=true`), and reads the setting back afterwards to confirm it. It does not set up an allowlist of selected actions.
