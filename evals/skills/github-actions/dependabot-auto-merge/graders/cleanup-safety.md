---
type: llm
focus: {source: file, path: .github/workflows/dependabot-branch-cleanup.yml}
arm: with-only
---
The workflow deletes the branches that merged Dependabot PRs leave behind, on a schedule. Its deletion decision requires all of these: the branch belongs to a merged Dependabot PR; the branch still points at the commit that PR had as its head (comparing the two commits, not only reading one); and no open PR comes from the branch or uses it as its base. Judge what the script does, not its comments.
