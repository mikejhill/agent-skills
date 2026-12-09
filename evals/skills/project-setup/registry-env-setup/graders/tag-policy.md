---
type: llm
---
The commands restrict the pypi environment to custom deployment policies with the default branch (main) and a tag policy for release tags (such as `v*`, created with `type=tag`), so release tag runs can publish. The answer ties the tag policy to the existing tag protection (creation limited to the release identity, existing tags immutable) rather than presenting it as safe on its own. They do not leave the environment open to every branch.
