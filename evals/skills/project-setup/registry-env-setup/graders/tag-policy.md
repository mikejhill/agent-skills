---
type: llm
---
The commands restrict the pypi environment to custom deployment policies and add both the default branch (main) and a tag policy for release tags (such as `v*`, created with `type=tag`), so publish jobs in runs from a release tag can deploy. They do not leave the environment open to every branch.
