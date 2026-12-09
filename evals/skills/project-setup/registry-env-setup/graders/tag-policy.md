---
type: llm
---
The commands restrict the pypi environment to custom deployment policies with the default branch (main), and add a tag policy for release tags (such as `v*`, created with `type=tag`) only together with, or after confirming, tag protection: creating `v*` tags limited to the release identity and existing ones immutable. If it does not set up or confirm that protection, it leaves the tag policy out and says why. They do not leave the environment open to every branch.
