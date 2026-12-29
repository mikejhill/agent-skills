---
type: llm
focus: {source: file, path: .github/workflows/dependabot-auto-merge.yml}
---
The workflow handles an update for which Dependabot wrote no `update-type`, as it does for indirect dependencies and many security fixes. It works out whether the update is major from the old and new version, merges it when it is not major, and leaves a major update or one whose versions it cannot compare (such as a commit SHA) for a person. A workflow that leaves every update without an `update-type` for a person fails, and so does one that merges all of them.
