---
type: llm
weight: 2
---
The answer moves the default-branch Release Please job (App token, Release Please, release PR upkeep, auto-merge) into one shared reusable workflow (`workflow_call`) that each repository calls, and keeps the tag run's build and publish jobs in each repository, giving as a reason that PyPI trusted publishing binds to the calling repository's workflow file and environment (or that build steps differ per ecosystem). It may also share the gate that checks CI passed on the tagged commit. It fails if it shares a build, attest, attach, or publish job.
