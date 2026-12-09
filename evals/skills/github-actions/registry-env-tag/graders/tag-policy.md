---
type: llm
---
The answer says to add a tag deployment policy for the release tag pattern (such as `v*`) to the pypi environment while keeping the main branch allowed, and then to retry publishing v1.4.0, either by re-running the failed job of the same run or by re-running the release from the tag (for example `gh workflow run release.yml --ref v1.4.0`). It does not recommend removing the environment's deployment restriction altogether, or building and publishing from the main branch instead of the tag.
