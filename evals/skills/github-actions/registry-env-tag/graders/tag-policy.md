---
type: llm
---
The answer says to change the pypi environment's deployment policy to the release tag pattern (such as `v*`), removing the main branch policy since only tag runs publish, conditioned on (or after confirming) release tags being protected: only the release identity can create them and they cannot be moved or deleted. To get v1.4.0 out, it prefers re-running the failed job of the same run, which reuses the already built files, and offers a fresh run from the tag only as a fallback (for example when the run is too old to re-run). It does not recommend removing the environment's deployment restriction altogether, or building and publishing from the main branch instead of the tag.
