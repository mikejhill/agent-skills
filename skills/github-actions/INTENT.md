# Intent

Define GitHub Actions standards for any releasable project, regardless of language, so CI, release, and deploy workflows are fast, secure, and maintainable.

## Goals

1. Every workflow enforces Conventional Commits and Release Please releases that agents can complete autonomously.
2. CI validates and never publishes; release ships; deploy promotes. The concerns stay separate.
3. Test results and failures are visible on the run page.
4. Workflows resist injection and supply-chain attacks, and stay on current action versions.

## Requirements

- Mandatory practices: Conventional Commits (validated in CI) and Release Please (release PR, generated changelog, tags created only by automation).
- At minimum a CI workflow (`push` and `pull_request`) and a release workflow; deploy is optional.
- Releases are automatic and low friction: the release PR passes normal required checks and an agent can merge it. No manual approval gate or ruleset bypass by default.
- Mutation testing never blocks a merge or release, yet its findings must get resolved: survivors become agent-workable issues, the floor only rises (automatically by PR), and lowering it is a labelled, deliberate change. An advisory diff run gives PR authors early feedback.
- Release steps run strictly in order, with validation before publishing and no partial releases.
- Performance: Linux runners, built-in caching saved only from the default branch, parallel jobs, concurrency control, path-aware jobs behind the aggregate check, and timeouts. Release latency is minimized: an App identity instead of check polling, optional release PR auto-merge, parallel native builds.
- Multi-environment matrix builds with `fail-fast: false`.
- JUnit test reporting on every test run, plus job summaries.
- Explicit minimal permissions, no expression injection, safe fork handling, OIDC publishing where available.
- Only trusted, maintained actions, on their latest major versions, with `references/actions.md` as the single source for pins. No Node-runtime override variables.
- README status badges for CI, Release, and License.

## Log

- 2026-11-10: Imported into the SkillSinc library layout. Requirements above are taken from the existing skill.
- 2026-11-22: [agent] Migrated to the `skill-development` standard. `SKILL.md` cut from 661 lines (over the 500 limit) to about 100. Security, trusted actions, and presentation (reporters, summaries, badges) moved to new references. The release trigger now follows the project's release policy, with `workflow_dispatch` as the default, because `project-setup`'s GitHub profile prefers automatic releases from verified source. The curated action list is marked as needing verification, since several pins in it lag their latest majors.
- 2026-11-22: [operator] "Release trigger: Prefer automatic releases." Release workflow now runs on `workflow_run` after CI succeeds on a default-branch push; non-releasable pushes end successfully; `workflow_dispatch` kept only for force-patch.
- 2026-11-22: [agent] Codex review fixes on the migration: quoted-safe concurrency rule; node24 check applies only to JavaScript actions.
- 2026-11-22: [agent] Second Codex review fixes: manual release runs require force-patch and passing CI for the same SHA; default branch taken from the repository, not hard-coded; release push leased to the verified SHA; CI examples drop `paths-ignore` so docs-only pushes cannot strand a release.
- 2026-11-22: [agent] Third Codex review fixes: removed the manual release trigger (every release comes from a CI-verified commit); a read-only gate job matches the default branch case-sensitively; release concurrency and write permission moved to the job.
- 2026-11-22: [agent] Fourth (final) Codex review fixes: workflow-level concurrency serializes the whole release, downstream jobs included, while ineligible runs get a unique group; optional OIDC and attestation scopes go on the consuming job.
- 2026-11-22: [agent] Removed named references to other skills and instruction files; adjacent concerns are now described by capability ("any ... standards the user has") so the skill stands alone.
- 2026-11-22: [agent] Codex review: kept the safeguards that used to come from the removed references inline (review-clone cleanup checks and scratch defaults, credential file permissions, verifying release prerequisites).
- 2026-11-28: [operator] "Release processes (Release Please), including how permissioning on this is done (in short, agents should be able to release autonomously with low friction)." "Avoid mutation testing on the critical path, since it is extremely slow." Replaced the direct `workflow_run` release with the Release Please pattern used in the owner's projects (release PR, checks started by approve-or-dispatch, build from tag, attest, publish, tag-based recovery). Added `verification-workflows.md` (CodeQL, scheduled mutation with score and execution-failure issues, dependency audit).
- 2026-11-28: [agent] Codex review fixes: release PR checks bound to the reported PR and to each required workflow (approve held runs, dispatch only missing ones); registry publish waits for attestation and attachment; recovery runs from the tag ref so provenance names the tagged commit, and verifies the release exists; source defects ship as a new patch; deploy dispatched from the final job; deliverables staged in `release-files/`; PEP 440 version comparison; split tag rulesets; dependency audit reads the lockfile.
- 2026-11-28: [agent] Codex round 2: held runs detected by conclusion; check step runs even when a release was created; build hands off to a run from the tag when the tag is not the run's commit; draft release attached then published (immutable releases); attached assets never replaced; per-ecosystem version and smoke checks; source-packaging registries compare digests with the attested file; CodeQL on merge_group with actions: read; audit export excludes the local project.
- 2026-11-28: [agent] Codex round 3: draft release checked in the write-scoped job; refused approvals fall back to dispatch, and an App token is preferred when PR-event checks or a tag creation rule are required; per-tag concurrency group; `latest` image only for the latest stable release; Rust smoke test from the staged crate; mutation exit codes normalized; audit gate reads structured fix data.
- 2026-11-28: [agent] Codex round 4 (final): PR branch updates use the release identity; build requires a successful release job on pushes; prereleases flagged before the draft is published; npm check reads the packaged manifest; source-packaging registries verified after upload or uploaded directly; `latest` promotion serialized and rechecked; deploy dispatch authenticated; audit gate rejects incomplete reports. Stopped after four rounds, matching earlier PRs.
- 2026-11-29: [operator] From an upgrade of a reference project: "identify any appropriate ways to improve speed for CI and releases." Added: "Mutation tests are extremely slow, so they should not be included as blockers for any activities. However, they are also highly valuable. Several repositories currently run them asynchronously, but this also means that there is not a robust mechanism to ensure that poor test results are resolved. I would like to ensure that such a mechanism exists." "Actions can delay merges." "Releases can be delayed as well." Approved: caches saved only from the default branch; GitHub App token as the default release identity (approve-or-dispatch kept as fallback); opt-in release PR auto-merge; parallel native release builds; path-aware CI jobs; marker-stripped dependency audit with an inline gate; all action pins refreshed with `actions.md` as the single source (setup-uv has no major tags after v7, so it is pinned exactly); mutation diff run on PRs, `agent-ready` score issues with overdue escalation, floor ratchet PR, and a CI guard against lowering the floor.
- 2026-12-06: [operator] Release secrets move from repository level to a `main` environment limited to the default branch. The Release Please job and the mutation `alert` and `ratchet` jobs declare `environment: main`; publish jobs keep their registry environments; the client ID stays a repository variable so a job without the environment fails loudly. Identity is chosen by owner (the user's App for their own repositories, or a repository-scoped PAT for other owners), and App tokens request only the permissions each step needs. No environment reviewers.
- 2026-12-06: [agent] Codex review fixes: mutation `alert` and `ratchet` fall back to the release PAT when no App token exists; check dispatch is only for the token-only fallback; shared App limited to one trust boundary. Eval cases added.
- 2026-12-06: [agent] Codex round 3: jobs that can read a release credential pin full commit SHAs (pinning rule in `actions.md`); eval graders check the actual token wiring.
