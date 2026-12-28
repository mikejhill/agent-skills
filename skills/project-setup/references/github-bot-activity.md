# Dependency updates and bot notifications on GitHub

The target settings, not permission to change them: apply a change only within the user's authorization.

## Dependency update auto-merge

Dependabot PRs merge themselves once required checks pass: action updates and semver patch or minor package updates. Semver-major package updates wait for a person. The workflow itself belongs to the workflow standards; the repository must provide what it relies on. Check each before adding it:

```bash
gh api "repos/$OWNER/$REPO" -q '{auto_merge: .allow_auto_merge, squash: .allow_squash_merge, delete_branches: .delete_branch_on_merge}'
gh api "repos/$OWNER/$REPO/rules/branches/$BRANCH" \
  -q '[.[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context]'
gh api "repos/$OWNER/$REPO/rules/branches/$BRANCH" \
  -q '[.[] | select(.type == "pull_request") | .parameters | {approvals: .required_approving_review_count, code_owners: .require_code_owner_review}]'
```

| Prerequisite | Why |
| --- | --- |
| *Allow auto-merge* on | `gh pr merge --auto` fails without it |
| A required check on the default branch (the aggregate CI check) | Auto-merge waits only for required checks; with none, it merges at once |
| *Automatically delete head branches* on | Merged PRs should leave no branch behind. Merges made with the workflow token can skip it, so also add the scheduled branch cleanup from the workflow standards |
| Mandatory approvals at 0 | A required approval leaves every bot PR waiting for a person, which defeats the workflow |
| Dependabot `cooldown` (default 7 days) on every ecosystem | Version updates age before they merge unattended, so a compromised or broken release is likelier to be pulled first. Security updates skip the cooldown and merge once checks pass |
| Dependabot alerts and security updates on | `dependabot.yml` covers version updates only; without these, a vulnerable dependency gets no fix PR |
| Merge method, no merge queue | The workflow's merge method must be allowed (squash under this profile). A required merge queue blocks it, because the workflow's token cannot add PRs to the queue |

Read classic branch protection too (`repos/$OWNER/$REPO/branches/$BRANCH/protection`): its required checks, approvals, and `require_code_owner_reviews` apply alongside rulesets. Report a missing prerequisite instead of adding the workflow: without a required check, it would merge untested updates.

## Notifications from automation

GitHub notification settings are per account, with no per-repository or bots-only switch. Keep bot activity from emailing the user through repository configuration:

| Source | Cause | Setup rule |
| --- | --- | --- |
| A review request on every bot PR | A catch-all `CODEOWNERS` entry (`* @owner`) | In a repository with one maintainer, add no catch-all `CODEOWNERS` entry, and remove an existing one once code-owner review is known not to be required: check rulesets and classic branch protection (commands above), or take the user's word for it when you cannot check. Remove it without asking further when both rulesets and classic protection show the requirement off, or the user confirms it is off and nothing you have seen contradicts them. If any ruleset or classic protection requires it, keep the entry, whatever the user said, and show them the rule. Say which check or user confirmation the removal relies on. If there is neither a check nor a confirmation, keep it and ask the user to confirm first, and tell them why it matters: if code-owner review is required, removing the entry drops required review for the paths it owned |
| Workflow-filed issues | Assigning the owner, or @mentioning them in the body | Workflows apply a label and assign or mention nobody |
| Release and bot PR merge comments | An agent merges with the user's own credentials, which subscribes them | Merge bot PRs by auto-merge armed by the workflow, or as the release App |
| Everything in one repository | The user watches it with *All Activity* | Tell the user; watching is their per-repository choice (*Participating and @mentions* or *Custom* stops bot email) |

Keep review and code-scanning notifications on PRs that agents open as the user: those are real findings.
