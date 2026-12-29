# Security settings on GitHub

The target settings, not permission to change them: apply a change only within the user's authorization.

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
- GitHub does not apply this gate to merge queue groups, or to Dependabot PRs that default setup analyzed. Where either applies, report the gap. A repository whose Dependabot PRs merge unattended therefore uses an advanced CodeQL workflow, not default setup.
- Rulesets on a private repository need a paid plan. Without one, record the repository as an exception; paying or making it public is the user's decision.
- A repository with no language that CodeQL supports and no workflows gets no gate. Record that too.

## Security scan on pull requests

CodeQL reads neither dependencies nor container images, and Dependabot reports a vulnerable dependency only after it is merged. Every public repository with workflows or dependencies therefore also runs a security workflow on PRs: dependency review and a workflow scan (zizmor), behind one aggregate check. One that publishes a container image scans the image in CI.

1. Fix the findings that the workflow scan already has on the default branch, and merge the workflow.
2. Require its aggregate check in a ruleset of its own with no bypass. Do not add it to the ruleset that requires CI, whose bypass would then cover it. Copy the exact name from a finished PR run: a check from a shared workflow is named `<caller job> / <called job>`. Integration 15368 is GitHub Actions:

   ```json
   {
     "name": "Security scan - no bypass",
     "target": "branch",
     "enforcement": "active",
     "bypass_actors": [],
     "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
     "rules": [{
       "type": "required_status_checks",
       "parameters": {
         "strict_required_status_checks_policy": false,
         "required_status_checks": [{"context": "security / pass", "integration_id": 15368}]
       }
     }]
   }
   ```

3. Read the ruleset back like the CodeQL gate, bypass actors included, and confirm that an open PR shows the check as required and passing.

Dependency review does not run in private repositories without a paid plan. Record that gap.

## What no check catches

New advisories in unchanged code, fixes that Dependabot never opened, and alerts on the default branch block no PR, so somebody has to look. Where the owner's agents can run on a schedule, propose one weekly sweep over all repositories: read every open Dependabot, CodeQL, and secret alert, fix what a PR can fix, and report only what needs a decision. The user decides whether to create it.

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

## Secrets, vulnerability reports, and the workflow token

All of these are free in public repositories. Turn them on in every one:

```bash
gh api -X PATCH "repos/$OWNER/$REPO" --silent --input - <<'JSON'
{"security_and_analysis": {"secret_scanning": {"status": "enabled"}, "secret_scanning_push_protection": {"status": "enabled"}}}
JSON
gh api "repos/$OWNER/$REPO" --jq '.security_and_analysis | {secret_scanning, secret_scanning_push_protection}'   # both enabled

gh api -X PUT "repos/$OWNER/$REPO/private-vulnerability-reporting" --silent
gh api "repos/$OWNER/$REPO/private-vulnerability-reporting" --jq .enabled   # true

gh api -X PUT "repos/$OWNER/$REPO/actions/permissions/workflow" -f default_workflow_permissions=read --silent
gh api "repos/$OWNER/$REPO/actions/permissions/workflow"   # default_workflow_permissions is read; the other value is unchanged
```

- Before making the default token read-only, check that every job that writes declares its own `permissions`; a job that relies on the default fails afterwards.
- An open secret alert means the secret is exposed, even if the file is gone from the default branch. The owner revokes it at the provider first; only then is the alert closed. Never print the secret.
- In a private repository, secret scanning and push protection need a paid plan. Record the gap instead of changing the plan or the visibility.
