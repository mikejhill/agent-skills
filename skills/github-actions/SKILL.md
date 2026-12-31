---
name: github-actions
description: >-
  Standards for GitHub Actions workflows: CI, Release Please releases, CodeQL,
  mutation testing, caching, matrices, test reports, and security. Use when
  creating, changing, or reviewing workflow files, or debugging failed runs,
  including publish jobs rejected by environment protection.
---

# GitHub Actions

Produce CI, release, and deploy workflows that are fast, secure, and leave visible evidence. Configuring repository settings (rulesets, required checks, release permissions) is out of scope; follow any repository-setup standards the user has. Still verify the settings these workflows depend on, such as the `v*` tag ruleset and permission for Actions to create pull requests, and report any that are missing.

## Required practices

1. **Conventional Commits.** `type(scope)!: description`. `fix` bumps PATCH, `feat` MINOR, breaking MAJOR. Squash-merge repositories validate PR titles (`amannn/action-semantic-pull-request`) in their own required `pr-title.yml`, which also runs on `edited`; others lint each commit with `commitlint` in CI.
2. **Release Please.** Every default-branch push updates one release PR that bumps versions and writes `CHANGELOG.md` from commits. Merging it tags `vMAJOR.MINOR.PATCH` and publishes. Nobody tags, edits released changelog entries, or creates releases by hand. Protect `v*` tags with a ruleset. One tag, one release, one set of artifacts.
3. **Agents release autonomously.** The release PR is the only release decision. It passes the same required checks as any PR and needs no bypass, dispatch button, or reviewer, so an agent can merge it when green.

## Workflows

| Workflow | File | Trigger | Job |
| --- | --- | --- | --- |
| CI | `ci.yml` | `push` to default branch, `pull_request`, `merge_group` | Validate. Never publishes. |
| Release | `release.yml` | Default-branch `push`; `workflow_dispatch` from a release tag for recovery only | Release PR; on its merge, build from the tag, attest, publish |
| CodeQL | `codeql.yml` | `pull_request`, default-branch `push`, weekly | Security gate |
| Security | `security.yml` | `pull_request`, `merge_group`, default-branch `push` | Block new vulnerable dependencies and unsafe workflow code ([verification-workflows.md](references/verification-workflows.md#pull-request-security-scan)) |
| Mutation | `mutation.yml`; `mutation-pr.yml` | Weekly `schedule`, `workflow_dispatch`; `pull_request` for the diff run, never required | Score against `.mutation-floor`; open `agent-ready` issues; raise the floor by PR; annotate PR survivors |
| Dependabot auto-merge | `dependabot-auto-merge.yml` | `pull_request` from Dependabot, no checkout | Arm auto-merge for semver patch/minor updates; majors only with `DEPENDABOT_MERGE_MAJORS=true` ([dependabot.md](references/dependabot.md#auto-merge)) |
| Dependabot branch cleanup | `dependabot-branch-cleanup.yml` | Daily `schedule`, `workflow_dispatch` | Delete the branches those merges leave behind; install it with the auto-merge workflow ([dependabot.md](references/dependabot.md#branch-cleanup)) |
| Deploy (optional) | `deploy.yml` | `workflow_dispatch` from the release workflow's final job | Promote a release to an environment |

## CI rules

- Parallel jobs, no `needs` without a real dependency: lint, test, build (no publish). Add a `ci-pass` aggregator job as the single required check ([advanced-patterns.md](references/advanced-patterns.md)).
- Explicit top-level `permissions` (CI: `contents: read`, plus `checks: write` only for a reporter that creates checks).
- `concurrency` with `group: ci-${{ github.event.pull_request.number || github.run_id }}` and `cancel-in-progress: true`: a new push replaces a PR's running checks, and every default-branch commit keeps a result. Releases use `cancel-in-progress: false`.
- No `paths` or `paths-ignore` triggers in CI: a workflow that never starts leaves its required check pending. To spare docs-only PRs the heavy jobs, gate those jobs on a `changes` job instead; `ci-pass` still reports and counts skipped as passed. Filter only on `pull_request`; default-branch pushes and merge groups run everything ([advanced-patterns.md](references/advanced-patterns.md#path-aware-jobs)).
- Add `workflow_dispatch` to every required workflow that can run without a PR payload, so the release workflow can start it on its PR.
- Keep slow signals off the merge path. Mutation testing never blocks: a diff run annotates PRs, a weekly full run opens issues for agents and ratchets the floor, and a small required check only stops the floor from dropping silently ([mutation-testing.md](references/mutation-testing.md)).
- `timeout-minutes` on every job, at 2-3 times the expected duration.
- Linux runners unless the project needs another OS (Windows costs 2x, macOS 10x).
- Matrices use `fail-fast: false`, only supported combinations, and descriptive job names. Collect coverage on one leg and enforce the threshold with the ecosystem tool.
- Use setup actions' built-in caching before manual `actions/cache`. Restore caches on every run, but save them only from the default branch: PR caches are rarely reused and evict the default branch's warm caches from the repository quota. Use `save-cache` (setup-uv) or `save-if` (rust-cache); setup-gradle already writes only from the default branch. For setup actions without a switch, split `actions/cache/restore` and `actions/cache/save` once eviction shows up.
- Emit JUnit XML and publish it with a reporter in an `if: always()` step. A green run with no visible test results counts as no tests ([presentation.md](references/presentation.md)).

## Release sequence

1. Release Please job: open or update the release PR with the release identity, so its PR events start every required check. The project's setup standards choose it by owner (the user's release GitHub App for their own repositories, or a repository-scoped fine-grained PAT); its secret lives in a `main` environment limited to the default branch, and every job that uses it declares `environment: main`. The workflow declares its identity (`RELEASE_IDENTITY: app` or `pat`) and fails when that credential is missing. Only a repository that declares `github-token` falls back to approving the PR's held runs and dispatching each remaining required workflow on its branch; that cannot satisfy PR-title or code-scanning checks. Optionally arm auto-merge on the release PR (App or PAT only) so releases ship when checks pass.
2. On the release PR's merge, Release Please tags it with the release identity and creates a draft release. The tag push starts the build-and-publish run on exactly the tagged commit (with `github-token`, the release job dispatches it), so provenance names the tag. Default-branch runs never build or publish; registry environments allow only `tag:v*`, behind tag rulesets.
3. Before building, wait until CI has passed on exactly the tagged commit: the default-branch run that the merge started. Do not run the suite again on the tag, and do not accept a run from the release PR or another branch. CI's recovery dispatch must run the same tests as a default-branch push. A missing, failed, or cancelled run stops the release.
4. Check the artifact version equals the tag, install the artifact in a clean environment, and run it.
5. Attest provenance, attach files (never replacing an attached asset), then publish the draft release.
6. Publish to registries in separate jobs that wait for step 5, preferring OIDC trusted publishing. Dispatch any deploy from the final job, not on `release: published`.

Any failure stops the run. A `workflow_dispatch` run from an existing release tag (`--ref vX.Y.Z`) repeats steps 3-6 for transient failures and never creates a release; a defect in the tagged source needs a new patch release. Full YAML and permissions: [release-automation.md](references/release-automation.md).

## Security

- Never put `${{ github.event.* }}` user-controlled values (titles, branch names, bodies) directly in `run:`. Pass them through `env:`.
- Never use `pull_request_target` with a checkout of PR code. Use the two-workflow pattern.
- Grant `id-token: write` and other write scopes per job, only where needed.
- `GITHUB_TOKEN` events do not trigger other workflows, except `workflow_dispatch` and `repository_dispatch`. Dispatch the target, or use a GitHub App token.
- Pin every action, in every workflow and composite action, to a full commit SHA with the exact version as a comment (`owner/action@<40-hex SHA> # vX.Y.Z`); never pin a branch head ([actions.md](references/actions.md) covers publishers without release tags). Examples in this skill show tags for readability: resolve each to its commit. Repositories also require SHA pinning (*Settings → Actions → General*; verify and report it, don't change it): GitHub then fails a tag or branch ref at job setup, including one inside a third-party composite action, unless a workflow lockfile covers it; pin literal SHAs regardless, and check a new composite action's own `uses:` lines before adopting it. Pin reusable workflows the same way, although the setting does not enforce it for them ([security.md](references/security.md#action-pinning)). Verify the tag exists, and that a JavaScript action runs on `node24` (Docker and composite actions have no Node runtime). Never set `FORCE_JAVASCRIPT_ACTIONS_TO_NODE*` or `ACTIONS_ALLOW_USE_UNSECURE_NODE_VERSION`.
- Use only trusted, maintained actions ([actions.md](references/actions.md)), and enable Dependabot for `github-actions`, with a 7-day cooldown and the auto-merge workflow.
- Bot activity must not email the user: workflows label issues instead of assigning or mentioning a person, and bot PRs merge by auto-merge or the release App, not with the user's own credentials.

Details: [security.md](references/security.md).

## Avoid

Manual tags or releases, hand-edited released changelog entries, release pushes that need a ruleset bypass, mutation testing as a PR gate, publishing without tests, default permissions, `continue-on-error: true` to hide failures, `version: latest` in lint actions, mixing CI and release, and stale action majors.

## Checklist

- [ ] `actionlint` passes on every changed workflow. If it is not on PATH, run `uvx --from actionlint-py actionlint`; never build it from Go source. If neither runs, report the check as not run.
- [ ] Each `uses:` is pinned to the full commit SHA of its latest release, verified with `gh api repos/<owner>/<repo>/releases/latest`, with that version as a comment.
- [ ] README has CI, Release, and License badges under the title ([presentation.md](references/presentation.md)).

## References

- [ci-workflow-examples.md](references/ci-workflow-examples.md): read when writing a CI workflow: a shared skeleton, the PR title workflow, and jobs per ecosystem (Gradle, Python with uv, Node.js, Go, Rust, .NET).
- [release-automation.md](references/release-automation.md): read when writing a release or deploy workflow, Release Please config, attestation, or recovery steps. To change one job, read its sections, not the whole file.
- [release-ecosystems.md](references/release-ecosystems.md): read when writing or changing the release workflow's build and publish jobs, or checking what they publish (PyPI's sdist rules included): Python, Node.js, Gradle, Go, Rust, .NET, Docker.
- [dependabot.md](references/dependabot.md): read when configuring Dependabot or merging its PRs automatically.
- [verification-workflows.md](references/verification-workflows.md): read when adding CodeQL, dependency review, a workflow or container scan, dependency audits, or performance and UX evidence.
- [mutation-testing.md](references/mutation-testing.md): read when adding mutation testing: the weekly run, the pull request diff run, and the floor guard.
- [advanced-patterns.md](references/advanced-patterns.md): read for reusable workflows, composite actions, the `ci-pass` job, fork PRs, dynamic matrices, monorepos, and debugging.
- [security.md](references/security.md): read when setting permissions, tokens, publishing auth, or action pinning.
- [actions.md](references/actions.md): read when choosing an action.
- [presentation.md](references/presentation.md): read when adding test reporters, job summaries, annotations, or README badges.
