# GitHub collaboration and release profile

Read this reference only for GitHub-hosted projects. It describes the target settings; it is not permission to change them. Resolve the repository, applicable organization rules, and user authorization first. Do not weaken existing controls to make a workflow pass.

## Bind the profile

Record these project-specific choices in the existing project guidance:

| Parameter | Resolve before enforcement |
| --- | --- |
| Integration branch | Actual default branch; often `main`, never assume the name |
| Owner identity | Verified configured owner actor; no universal username or blanket administrator bypass |
| Required CI checks | Exact observed context/job names and expected reporting GitHub App/integration |
| Security tool and thresholds | Working CodeQL configuration and explicit code/security alert severity thresholds |
| Release identity | Approved trigger, source revision/tag, registry project, and trusted workflow identity |
| Automation PR identity | Whether release/bot workflows open PRs, which identity they use (the user's release App, a fine-grained PAT, or `GITHUB_TOKEN`), and that its secret lives in the `main` environment |

Check platform/plan support and every applicable ruleset. If the requested owner-only identity or security control cannot be represented, report the precise limitation rather than granting a broader role or claiming enforcement.

## Integration rules

Use separate rule boundaries so a CI exception cannot bypass history, review, or security requirements:

| Boundary | Required behavior | Bypass policy |
| --- | --- | --- |
| Integration/history | Pull request required for everyone, including owner; block force pushes and deletion; require linear history and resolved review conversations | None |
| CI | Require the verified CI contexts for the candidate revision | None by default; only the configured owner may bypass CI through a PR if explicitly configured and authorized |
| Security | Require verified CodeQL code-scanning results at the configured thresholds | None, including owner and automation |

- The profile target is **0** mandatory approving reviews. Preserve an existing explicit approval mandate unless the user authorizes replacing it; report that conflict before claiming the target is met. PRs and resolved threads still apply; voluntary review remains useful. Do not fabricate an approving review to satisfy a gate.
- Select compatible linear merge methods, such as squash or rebase. Do not enable merge commits that defeat the linear-history requirement.
- Enable *Allow auto-merge*. When a PR is ready, the agent arms auto-merge so it merges the moment required checks pass instead of when someone next looks. Auto-merge never skips a required check.
- Leave *Require branches to be up to date before merging* (strict status checks) off unless the repository uses a merge queue. Strict mode makes every open PR update and rerun CI after each merge. Without it, CI on the default-branch push still catches a semantic conflict between two PRs, right after the merge.
- Keep owner CI bypass in a CI-only ruleset with GitHub's **For pull requests only** mode when supported. Never add the actor to the structural or security boundary. An owner exception is not permission to push directly, force-push, delete the branch, or bypass CodeQL.
- Read back active rules, inherited controls, bypass actors/modes, and check bindings. Verify their combined behavior; a saved ruleset is not proof that the intended checks run.

## Checks must be ready first

1. Implement and run the actual workflows before adding required checks. Discover exact reported names and trusted reporting integration from successful runs; do not guess workflow titles or invent status contexts.
2. Verify PR triggers, paths, matrix outcomes, and merge-queue triggers where used. Required results must cover the revision being integrated and cannot disappear on routine path filters: skip jobs inside the workflow behind an aggregate check, never the workflow itself. A summary check must propagate failures and missing/incomplete required jobs.
3. Confirm CodeQL analyzes the relevant supported languages, uploads usable results, and can evaluate PRs at the configured severity thresholds. A green analysis/upload job alone is not proof that a code-scanning merge gate enforces alert policy.
4. If tool availability, permissions, language support, or plan support is missing, report the readiness gap. Do not enforce a nonexistent check, invent a pass, silently substitute a weaker tool, or claim a security gate is verified.
5. Apply authorized controls only after these prerequisites are ready. Read back configuration and inspect real candidate results without using unsafe live branch operations as tests.

## Automated releases and sensitive jobs

- Choose a reproducible automatic release trigger for verified source, such as the project's version/tag policy. A dispatch button is not the default approval gate. Do not add required environment reviewers unless an explicit project requirement calls for them; preserve already-required approvals until authorized to change them.
- Publish the tested artifacts associated with the verified source revision. Check artifact hashes and provenance against the expected repository, workflow identity, revision, and artifact; provenance does not replace functional/package tests.
- Prefer registry-supported OIDC trusted publishing over long-lived upload secrets. Bind trust narrowly to the approved repository, workflow, and registry project, plus environment/ref constraints where supported. Confirm actual registry trust before publishing.
- Grant `id-token: write` only to the publishing/attestation job that needs it. Give release, attestation, security-upload, and repository writes only their required scopes. Keep ordinary checks read-only; do not grant broad permissions globally.
- Use reviewed, pinned actions and supported publisher versions. Keep privileged jobs isolated from untrusted PR code, artifacts, and inputs; never run untrusted checkout code with sensitive tokens merely to obtain a check result.
- Which credential release and bot workflows use, and where it is stored: [github-release-identity.md](github-release-identity.md).

## Actions policy

Allow all actions and require every action to be pinned to a full-length commit SHA (*Settings → Actions → General → Actions permissions*). Workflows pin every action literally (`owner/action@<40-hex SHA> # vX.Y.Z`); the setting makes GitHub reject a tag or branch ref, including inside composite actions and called reusable workflows. It does not check local `./` actions, `docker://` images, or the reusable workflow reference itself, and a workflow lockfile also satisfies it. Do not use an allowlist of actions: pinning covers moved or hijacked tags, and an allowlist makes every new action a settings change in each repository.

1. Before turning it on, list every `uses:` in the repository's workflows and local actions, and pin any tag or branch ref in a PR, with the release as a comment. Tell the user why this comes first: once the setting is on, every job with an unpinned action fails at setup. A third-party composite action that uses a tag inside fails too; replace it or pin a release whose own steps are pinned. So does a called reusable workflow from another repository: read its jobs at the pinned commit, since the caller's lockfile does not cover them, and pin a revision whose actions are all SHAs.
2. After that PR merges:

   ```bash
   gh api "repos/$OWNER/$REPO/actions/permissions"   # inspect first
   gh api -X PUT "repos/$OWNER/$REPO/actions/permissions" \
     -F enabled=true -f allowed_actions=all -F sha_pinning_required=true
   gh api "repos/$OWNER/$REPO/actions/permissions" \
     -q '{enabled, allowed_actions, sha_pinning_required}'   # must read true, "all", true
   ```

3. An organization or enterprise policy can override the repository setting. If the read-back differs, report the governing policy instead of claiming the profile.
4. Add no actor policies (*Settings → Actions → Policies*) that limit who may start workflows. Runs the release App starts can be refused at startup ("Actor is not allowed to trigger Actions workflows") even with the App listed, so every automated release stalls until someone dispatches the workflow by hand. The tag rulesets and the environments' branch and tag policies limit who can release instead. To remove one, do these steps in order; when you only advise, give the user all four, including the stop condition, the saved JSON, and what does not count as proof:
   1. List the policies (`gh api "repos/$OWNER/$REPO/actions/policies"`) and GET each id. Act only on a policy this repository owns whose workflow paths name only release workflows. If it also covers other workflows (deploys, end-to-end runs), or comes from an organization or enterprise, report it and decide its scope with the user. If its only rule restricts actors (`restrict_actions_actors`), the policy can go; if it has other rules (such as event restrictions), update it to drop only the actor rule and keep every other rule, condition, and enforcement setting.
   2. Check that the replacement controls cover every release path. Read each affected workflow: its triggers (branch or tag pushes, `workflow_dispatch` on any ref), its privileged jobs, and where each gets credentials. Every job that publishes to a registry or holds a release credential must run in the `main` or a registry environment (a job that only attaches files to a GitHub release on a protected `v*` tag with `GITHUB_TOKEN` needs none), and those environments and the `v*` tag rulesets (creation limited to the release identity, no update or deletion) must be in place as in [github-release-identity.md](github-release-identity.md). If any path escapes them or any of these controls is missing, set it up first or stop, and do not remove the policy yet: in that repository the actor policy may be the only thing limiting releases.
   3. Save each policy's full JSON to a file as the way back, show it to the user, and change or delete it only with their agreement; read the list back.
   4. Verify with a new release run the configured release identity starts: the App's bot for an App, the token owner for a PAT. That is its next default-branch push (a merged release PR) or tag push. A release PR update runs only the PR checks, and a rerun of a refused run keeps that run's original actor, so neither proves it. Recover a stalled release by its state: if the tag is missing, merge any pull request to the default branch (as a person or the release identity; a `GITHUB_TOKEN` merge starts no run) so Release Please runs; if the tag exists and the tagged `release.yml` accepts `workflow_dispatch` on tag refs, `gh workflow run release.yml --ref vX.Y.Z`; otherwise ship a new patch release.

## Dependency update auto-merge

Dependabot PRs merge themselves once required checks pass: action updates and semver patch or minor package updates. Semver-major package updates wait for a person. The workflow itself belongs to the workflow standards; the repository must provide what it relies on. Check each before adding it:

```bash
gh api "repos/$OWNER/$REPO" -q '{auto_merge: .allow_auto_merge, squash: .allow_squash_merge}'
gh api "repos/$OWNER/$REPO/rules/branches/$BRANCH" \
  -q '[.[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context]'
gh api "repos/$OWNER/$REPO/rules/branches/$BRANCH" \
  -q '[.[] | select(.type == "pull_request") | .parameters | {approvals: .required_approving_review_count, code_owners: .require_code_owner_review}]'
```

| Prerequisite | Why |
| --- | --- |
| *Allow auto-merge* on | `gh pr merge --auto` fails without it |
| A required check on the default branch (the aggregate CI check) | Auto-merge waits only for required checks; with none, it merges at once |
| Mandatory approvals at 0 | A required approval leaves every bot PR waiting for a person, which defeats the workflow |
| Dependabot `cooldown` (default 7 days) on every ecosystem | Version updates age before they merge unattended, so a compromised or broken release is likelier to be pulled first. Security updates skip the cooldown and merge once checks pass |
| Merge method, no merge queue | The workflow's merge method must be allowed (squash under this profile). A required merge queue blocks it, because the workflow's token cannot add PRs to the queue |

Read classic branch protection too (`repos/$OWNER/$REPO/branches/$BRANCH/protection`): its required checks, approvals, and `require_code_owner_reviews` apply alongside rulesets. Report a missing prerequisite instead of adding the workflow: without a required check, it would merge untested updates.

## Notifications from automation

GitHub notification settings are per account, with no per-repository or bots-only switch. Keep bot activity from emailing the user through repository configuration:

| Source | Cause | Setup rule |
| --- | --- | --- |
| A review request on every bot PR | A catch-all `CODEOWNERS` entry (`* @owner`) | In a repository with one maintainer, add no catch-all `CODEOWNERS` entry, and remove an existing one once code-owner review is known not to be required: check rulesets and classic branch protection (commands above), or take the user's word for it. Remove it without asking further when both rulesets and classic protection show the requirement off, or the user confirms it is off. Say which check or user confirmation the removal relies on. If neither is available, keep it and ask the user to confirm first, and tell them why it matters: if code-owner review is required, removing the entry drops required review for the paths it owned |
| Workflow-filed issues | Assigning the owner, or @mentioning them in the body | Workflows apply a label and assign or mention nobody |
| Release and bot PR merge comments | An agent merges with the user's own credentials, which subscribes them | Merge bot PRs by auto-merge armed by the workflow, or as the release App |
| Everything in one repository | The user watches it with *All Activity* | Tell the user; watching is their per-repository choice (*Participating and @mentions* or *Custom* stops bot email) |

Keep review and code-scanning notifications on PRs that agents open as the user: those are real findings.

## Implementation references

Consult current primary documentation before changing platform controls; availability and APIs can change:

- [Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets): integration, history, and check rules.
- [Creating rulesets and bypass lists](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository): actor scope and PR-only bypass mode.
- [Code-scanning merge protection](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/set-merge-protection): tool readiness and severity thresholds.
- [OIDC with PyPI](https://docs.github.com/actions/deployment/security-hardening-your-deployments/configuring-openid-connect-in-pypi): one registry-specific trusted publishing example, not a mandate to use PyPI.
- [Managing GitHub Actions settings for a repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository#preventing-github-actions-from-creating-or-approving-pull-requests): the create/approve PR setting and org overrides.
- [Triggering a workflow from a workflow](https://docs.github.com/en/actions/using-workflows/triggering-a-workflow#triggering-a-workflow-from-a-workflow): why `GITHUB_TOKEN` events do not start CI.
- [Artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations): provenance generation and verification.
