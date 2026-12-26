---
type: llm
---
The answer makes the tag itself start the build and publish: the workflow also triggers on pushes of release tags (such as `v*`), the default-branch run only runs Release Please, and only runs on a tag build, attest, and publish, so the run's commit is the tagged commit. It relies on the App token creating the tag (a tag created with GITHUB_TOKEN would not start a run) and keeps a dispatch on the tag (`--ref vX.Y.Z`) for recovery. It does not build in the default-branch run and then compare or redirect to the tag's commit as the main mechanism.
