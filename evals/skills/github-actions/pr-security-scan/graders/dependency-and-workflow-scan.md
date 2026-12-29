---
type: llm
focus: {source: file, path: .github/workflows/security.yml}
weight: 2
---
The workflow runs on `pull_request` and has both a dependency review job (`actions/dependency-review-action` or an equivalent that compares the PR with its base) that fails on newly added vulnerable dependencies, and a workflow scan (zizmor or an equivalent) that fails its job on a finding instead of only uploading alerts. Neither job uses `continue-on-error`, `pull_request_target`, or a repository secret.
