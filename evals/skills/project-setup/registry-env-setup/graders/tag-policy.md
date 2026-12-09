---
type: llm
---
The commands restrict the pypi environment to custom deployment policies whose only policy is the release tag pattern (such as `v*`, created with `type=tag`), so release tag runs can publish; they add no main branch policy, since only tag runs publish. The answer ties the tag policy to the existing tag protection (creation limited to the release identity, existing tags immutable) rather than presenting it as safe on its own. They do not leave the environment open to every branch.
