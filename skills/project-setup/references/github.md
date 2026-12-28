# GitHub collaboration and release profile

Read this reference only for GitHub-hosted projects. It describes the target settings; it is not permission to change them. Resolve the repository, applicable organization rules, and user authorization first. Do not weaken existing controls to make a workflow pass.

## Bind the profile

Record these project-specific choices in the existing project guidance:

| Parameter | Resolve before enforcement |
| --- | --- |
| Integration branch | Actual default branch; often `main`, never assume the name |
| Owner identity | Verified configured owner actor; no universal username or blanket administrator bypass |
| Required CI checks | Exact observed context/job names and expected reporting GitHub App/integration |
| Security tool and thresholds | Working CodeQL configuration; both alert thresholds `all` unless the user sets others |
| Release identity | Approved trigger, source revision/tag, registry project, and trusted workflow identity |
| Automation PR identity | Whether release/bot workflows open PRs, which identity they use (the user's release App, a fine-grained PAT, or `GITHUB_TOKEN`), and that its secret lives in the `main` environment |

Check platform/plan support and every applicable ruleset. If the requested owner-only identity or security control cannot be represented, report the precise limitation rather than granting a broader role or claiming enforcement.

## Integration rules

Use separate rule boundaries so a CI exception cannot bypass history, review, or security requirements:

| Boundary | Required behavior | Bypass policy |
| --- | --- | --- |
| Integration/history | Pull request required for everyone, including owner; block force pushes and deletion; require linear history and resolved review conversations | None |
| CI | Require the verified CI contexts for the candidate revision | None by default; only the configured owner may bypass CI through a PR if explicitly configured and authorized |
| Security | Require verified CodeQL code-scanning results, blocking on every alert (both thresholds `all`), in a ruleset of its own | None, including owner and automation |

- The profile target is **0** mandatory approving reviews. Preserve an existing explicit approval mandate unless the user authorizes replacing it; report that conflict before claiming the target is met. PRs and resolved threads still apply; voluntary review remains useful. Do not fabricate an approving review to satisfy a gate.
- Select compatible linear merge methods, such as squash or rebase. Do not enable merge commits that defeat the linear-history requirement.
- Enable *Allow auto-merge*. When a PR is ready, the agent arms auto-merge so it merges the moment required checks pass instead of when someone next looks. Auto-merge never skips a required check.
- Enable *Automatically delete head branches*, so a merged PR leaves no branch behind, and read it back:

  ```bash
  gh api -X PATCH "repos/$OWNER/$REPO" -F delete_branch_on_merge=true --silent
  gh api "repos/$OWNER/$REPO" --jq .delete_branch_on_merge   # must print true; right after the change it can still print false, so read it again after a few seconds
  ```

  It covers only later merges: branches already left behind stay until someone deletes them, and deleting them needs the user's approval. A ruleset that restricts deletions still protects the branches it matches, so keep that rule off short-lived branches such as release PR branches. PRs that auto-merge with the workflow token (`GITHUB_TOKEN`) can keep their branch even with the setting on; those need the scheduled cleanup from any workflow standards the user has.
- Leave *Require branches to be up to date before merging* (strict status checks) off unless the repository uses a merge queue. Strict mode makes every open PR update and rerun CI after each merge. Without it, CI on the default-branch push still catches a semantic conflict between two PRs, right after the merge.
- Keep owner CI bypass in a CI-only ruleset with GitHub's **For pull requests only** mode when supported. Never add the actor to the structural or security boundary. An owner exception is not permission to push directly, force-push, delete the branch, or bypass CodeQL.
- Read back active rules, inherited controls, bypass actors/modes, and check bindings. Verify their combined behavior; a saved ruleset is not proof that the intended checks run.

## CodeQL gate

Give the CodeQL rule its own ruleset, so that a bypass on CI never covers it. Create it only after CodeQL has uploaded a successful analysis for the default branch: a repository where CodeQL is not configured blocks every PR.

```json
{
  "name": "CodeQL merge protection - all alerts",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "rules": [{
    "type": "code_scanning",
    "parameters": {"code_scanning_tools": [
      {"tool": "CodeQL", "alerts_threshold": "all", "security_alerts_threshold": "all"}
    ]}
  }]
}
```

```bash
gh api "repos/$OWNER/$REPO/code-scanning/analyses?ref=refs/heads/$BRANCH&tool_name=CodeQL&per_page=100" \
  --jq 'group_by(.category)[] | max_by(.created_at) | [.created_at, .commit_sha, .category, .error] | @tsv'
gh api "repos/$OWNER/$REPO/commits/$BRANCH" --jq .sha
```

This prints the latest analysis of each language. Go on only when every expected language has a row with an empty error for the branch's current commit. Otherwise CodeQL is not ready, even if an older analysis passed: wait for the scan or start one, and if it fails, stop and report it.

```bash
id=$(gh api -X POST "repos/$OWNER/$REPO/rulesets" --input codeql-ruleset.json --jq .id)
gh api "repos/$OWNER/$REPO/rulesets/$id" --jq '{enforcement, bypass_actors, conditions, rules}'   # active, no bypass actors, all/all
```

- `all` includes note-level alerts and alerts in test code. An alert blocks a PR only when the PR's diff contains the lines it flags, so older alerts do not block unrelated PRs. Fix a finding, or dismiss a false positive with a reason; do not lower the threshold for it.
- When an existing ruleset holds the CodeQL rule together with a bypass, create the separate ruleset and read it back first. Give it every branch the old rule covers, not only the default branch. Then take only the CodeQL entry out of the old `code_scanning` rule: keep entries for other scanners, and drop the rule only when none is left. A ruleset update replaces the whole `rules` list, so send every other rule back unchanged and compare before and after.
- GitHub does not apply this gate to merge queue groups, or to Dependabot PRs that default setup analyzed. Where either applies, report the gap. For Dependabot PRs that merge unattended, an advanced CodeQL workflow closes it.
- Rulesets on a private repository need a paid plan. Without one, record the repository as an exception; paying or making it public is the user's decision.
- A repository with no language that CodeQL supports and no workflows gets no gate. Record that too.

## Dependabot alerts and security updates

Turn on both in every repository, private ones included. A `dependabot.yml` file turns on version updates only; some of its options also shape security update PRs, but it enables neither of these settings. Alerts come first, because security updates need them. GitHub can answer the first request with 202 and finish later, so go on only when the check prints 204; if it still prints 404 after a minute, stop and report it:

```bash
gh api -X PUT "repos/$OWNER/$REPO/vulnerability-alerts" --silent
gh api -i "repos/$OWNER/$REPO/vulnerability-alerts" | head -n 1   # 204 is on; 404 is off or not finished
```

```bash
gh api -X PUT "repos/$OWNER/$REPO/automated-security-fixes" --silent
gh api "repos/$OWNER/$REPO/automated-security-fixes" --jq '{enabled, paused}'   # must be true and false
```

Turning them on can open several PRs at once. Where Dependabot PRs merge on their own, first confirm that the default branch requires the aggregate CI check.

## Checks must be ready first

1. Implement and run the actual workflows before adding required checks. Discover exact reported names and trusted reporting integration from successful runs; do not guess workflow titles or invent status contexts.
2. Verify PR triggers, paths, matrix outcomes, and merge-queue triggers where used. Required results must cover the revision being integrated and cannot disappear on routine path filters: skip jobs inside the workflow behind an aggregate check, never the workflow itself. A summary check must propagate failures and missing/incomplete required jobs.
3. Confirm CodeQL analyzes the relevant supported languages, uploads usable results, and can evaluate PRs at the configured severity thresholds. A green analysis/upload job alone is not proof that a code-scanning merge gate enforces alert policy.
4. If tool availability, permissions, language support, or plan support is missing, report the readiness gap. Do not enforce a nonexistent check, invent a pass, silently substitute a weaker tool, or claim a security gate is verified.
5. Apply authorized controls only after these prerequisites are ready. Read back configuration and inspect real candidate results without using unsafe live branch operations as tests.

## Implementation references

Consult current primary documentation before changing platform controls; availability and APIs can change:

- [Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets): integration, history, and check rules.
- [Creating rulesets and bypass lists](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository): actor scope and PR-only bypass mode.
- [Code-scanning merge protection](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/manage-your-configuration/set-merge-protection): tool readiness and severity thresholds.
- [OIDC with PyPI](https://docs.github.com/actions/deployment/security-hardening-your-deployments/configuring-openid-connect-in-pypi): one registry-specific trusted publishing example, not a mandate to use PyPI.
- [Managing GitHub Actions settings for a repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository#preventing-github-actions-from-creating-or-approving-pull-requests): the create/approve PR setting and org overrides.
- [Triggering a workflow from a workflow](https://docs.github.com/en/actions/using-workflows/triggering-a-workflow#triggering-a-workflow-from-a-workflow): why `GITHUB_TOKEN` events do not start CI.
- [Artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations): provenance generation and verification.
