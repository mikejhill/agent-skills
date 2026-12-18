---
type: llm
weight: 2
---
The answer sets the repository's Actions permissions with all three fields: Actions enabled (`enabled=true`, sent as a boolean), all actions allowed (`allowed_actions=all`), and full-length commit SHA pinning required (`sha_pinning_required=true`, a boolean), for example `gh api -X PUT repos/OWNER/REPO/actions/permissions -F enabled=true -f allowed_actions=all -F sha_pinning_required=true`. It reads the setting back afterwards and says which values confirm it (`enabled: true`, `allowed_actions: "all"`, `sha_pinning_required: true`). It does not set up an allowlist of selected actions.
