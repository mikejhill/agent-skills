# GitHub collaboration and release profile

Read this reference only for GitHub-hosted projects. It defines the requested profile, not standing permission to change repository settings. Resolve the repository, applicable organization rules, and user authorization first. Do not weaken existing controls to make a workflow pass.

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

Mutation testing remains asynchronous on the default branch, outside required merge checks. Use the core skill's score rule: durable score alerts only below the configured threshold; equality and higher scores keep survivors in reports. Failed or incomplete execution raises a separate infrastructure/execution alert, never a score pass or score finding. Keep evidence and deduplicate alerts.

## Automated releases and sensitive jobs

- Choose a reproducible automatic release trigger for verified source, such as the project's version/tag policy. A dispatch button is not the default approval gate. Do not add required environment reviewers unless an explicit project requirement calls for them; preserve already-required approvals until authorized to change them.
- Publish the tested artifacts associated with the verified source revision. Check artifact hashes and provenance against the expected repository, workflow identity, revision, and artifact; provenance does not replace functional/package tests.
- Prefer registry-supported OIDC trusted publishing over long-lived upload secrets. Bind trust narrowly to the approved repository, workflow, and registry project, plus environment/ref constraints where supported. Confirm actual registry trust before publishing.
- Grant `id-token: write` only to the publishing/attestation job that needs it. Give release, attestation, security-upload, and repository writes only their required scopes. Keep ordinary checks read-only; do not grant broad permissions globally.
- Use reviewed, pinned actions and supported publisher versions. Keep privileged jobs isolated from untrusted PR code, artifacts, and inputs; never run untrusted checkout code with sensitive tokens merely to obtain a check result.
- This profile does not authorize publishing, changing a trusted publisher, adding credentials, changing repository permissions, or using an owner exception. Those actions still require task-specific authorization.

## Actions policy

Allow all actions and require every action to be pinned to a full-length commit SHA (*Settings → Actions → General → Actions permissions*). Workflows pin every action literally (`owner/action@<40-hex SHA> # vX.Y.Z`); the setting makes GitHub reject a tag or branch ref, including inside composite actions and called reusable workflows. It does not check local `./` actions, `docker://` images, or the reusable workflow reference itself, and a workflow lockfile also satisfies it. Do not use an allowlist of actions: pinning covers moved or hijacked tags, and an allowlist makes every new action a settings change in each repository.

1. Before turning it on, list every `uses:` in the repository's workflows and local actions, and pin any tag or branch ref in a PR. A third-party composite action that uses a tag inside fails too; replace it or pin a release whose own steps are pinned. So does a called reusable workflow from another repository: read its jobs at the pinned commit, since the caller's lockfile does not cover them, and pin a revision whose actions are all SHAs.
2. After that PR merges:

   ```bash
   gh api "repos/$OWNER/$REPO/actions/permissions"   # inspect first
   gh api -X PUT "repos/$OWNER/$REPO/actions/permissions" \
     -F enabled=true -f allowed_actions=all -F sha_pinning_required=true
   gh api "repos/$OWNER/$REPO/actions/permissions" \
     -q '{enabled, allowed_actions, sha_pinning_required}'   # must read true, "all", true
   ```

3. An organization or enterprise policy can override the repository setting. If the read-back differs, report the governing policy instead of claiming the profile.
4. Add no actor policies (*Settings → Actions → Policies*) that limit who may start workflows. Runs the release App starts can be refused at startup ("Actor is not allowed to trigger Actions workflows") even with the App listed, so every automated release stalls until someone dispatches the workflow by hand. The tag rulesets and the environments' branch and tag policies limit who can release instead. To remove one:
   1. List the policies (`gh api "repos/$OWNER/$REPO/actions/policies"`) and GET each id. Act only on a policy this repository owns whose workflow paths name only release workflows. If it also covers other workflows (deploys, end-to-end runs), or comes from an organization or enterprise, report it and decide its scope with the user. If its only rule restricts actors (`restrict_actions_actors`), the policy can go; if it has other rules (such as event restrictions), update it to drop only the actor rule and keep every other rule, condition, and enforcement setting.
   2. Check that the replacement controls cover every release path. Read each affected workflow: its triggers (branch or tag pushes, `workflow_dispatch` on any ref), its privileged jobs, and where each gets credentials. Every job that publishes to a registry or holds a release credential must run in the `main` or a registry environment (a job that only attaches files to a GitHub release on a protected `v*` tag with `GITHUB_TOKEN` needs none), and those environments and the `v*` tag rulesets (creation limited to the release identity, no update or deletion) must be in place as in the release identity steps below. If any path escapes them, fix it or stop: in that repository the actor policy may be the only thing limiting releases.
   3. Save each policy's full JSON, show it to the user, and change or delete it only with their agreement; read the list back.
   4. Verify with a new release run the configured release identity starts: the App's bot for an App, the token owner for a PAT. That is its next default-branch push (a merged release PR) or tag push. A release PR update runs only the PR checks, and a rerun of a refused run keeps that run's original actor, so neither proves it. Recover a stalled release by its state: if the tag is missing, merge any pull request to the default branch (as a person or the release identity; a `GITHUB_TOKEN` merge starts no run) so Release Please runs; if the tag exists and the tagged `release.yml` accepts `workflow_dispatch` on tag refs, `gh workflow run release.yml --ref vX.Y.Z`; otherwise ship a new patch release.

## Workflows that open pull requests

Release Please, dependency bumpers, and similar bots open PRs from Actions. GitHub blocks this by default, so a new repository fails with `GitHub Actions is not permitted to create or approve pull requests`. Configure it during setup instead of opening those PRs by hand.

1. **Repository setting.** Enable *Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests*. Keep the default token read-only; grant writes per job.

   ```bash
   gh api -X PUT "repos/$OWNER/$REPO/actions/permissions/workflow" \
     -f default_workflow_permissions=read \
     -F can_approve_pull_request_reviews=true
   gh api "repos/$OWNER/$REPO/actions/permissions/workflow"   # read back
   ```

   `can_approve_pull_request_reviews` is the API name for the create-and-approve checkbox. It needs repository admin. Approval stays harmless under this profile because mandatory approvals are 0; never use it to satisfy a required review.
2. **Job permissions.** Grant only the PR-opening job `contents: write` and `pull-requests: write` (add `issues: write` when the tool manages labels, as Release Please does). A job that reads the release key or PAT declares `environment: main` (step 5).

   ```yaml
   jobs:
     release-please:
       runs-on: ubuntu-latest
       environment: main   # releases the App key or PAT only on the default branch
       env:
         RELEASE_IDENTITY: app   # or pat (step 4); github-token only for the fallback
       permissions:
         # actions: write   # only for the GITHUB_TOKEN fallback that starts the PR's checks
         contents: write
         pull-requests: write
         issues: write
       steps:
         - id: app-token
           if: env.RELEASE_IDENTITY == 'app'
           uses: actions/create-github-app-token@v3
           with:
             client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
             private-key: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}
             permission-contents: write
             permission-pull-requests: write
             permission-issues: write
         # Fail the run unless exactly the declared credential is available.
         - name: Require the release identity
           env:
             APP_TOKEN: ${{ steps.app-token.outputs.token }}
             PAT: ${{ secrets.RELEASE_PLEASE_TOKEN }}
           run: |
             case "$RELEASE_IDENTITY" in
               app) test -n "$APP_TOKEN" ;;
               pat) test -n "$PAT" ;;
               github-token) test -z "$PAT" ;;
               *) false ;;
             esac
         - uses: googleapis/release-please-action@v5
           with:
             token: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN || github.token }}
   ```

3. **Organization policy.** If the PUT returns `409` or the checkbox is greyed out, the organization or enterprise disables it. Ask an org owner to allow it (*Organization settings → Actions → General → Workflow permissions*), or rely on the App token or PAT from step 4, which this setting does not restrict. Do not report the setup complete while the PR path is blocked.
4. **Release identity, chosen by owner.** PRs and pushes made with `GITHUB_TOKEN` start no workflows, so the release PR gets no checks and the release merge would not run the release workflow. A GitHub App token or a fine-grained PAT fixes both: the release PR gets real PR events (so PR-title and code-scanning gates report), and the identity can arm auto-merge on it. Read the owner first:

   ```bash
   gh repo view --json owner,visibility -q '.owner.login + " " + .visibility'
   gh api user -q .login   # the current user
   ```

   | Owner | Default identity |
   | --- | --- |
   | The current user, and the repository should release | A release GitHub App owned by the user: the preferred pattern (below) |
   | Any other account or organization, where the user can make a fine-grained PAT with that owner as resource owner | A fine-grained PAT for this repository only (procedure below) |
   | An owner the user cannot select as a PAT resource owner (a collaborator on someone else's personal repository, an outside collaborator restricted by the organization) | Ask the owner to provision the identity (their own App or PAT) |
   | Unclear, an organization the user controls, a repository that should stay on `GITHUB_TOKEN`, or a private repository where environments are unavailable | Ask the user before choosing |

   The user's explicit instructions for a repository override this table.

   **The user's release App.** If the user's own skills or instructions name a release App for their account, use it and its recorded client ID, and never create a second one. Otherwise offer to create one; it then serves every repository of theirs that releases. One App serves only repositories with the same trusted maintainers and secret handling: its private key is stored in every repository it serves, and that key can mint tokens for every repository in the installation, whatever scope a single run requests. Before adding a repository to the installation, confirm it sits inside that trust boundary; otherwise it needs its own App or a PAT.

   | Setting | Value |
   | --- | --- |
   | Owner | The user's personal account |
   | Permissions | Contents, Pull requests, and Issues read/write; Metadata read (automatic). Nothing else |
   | Webhook | Off |
   | Installable by | Only this account |
   | Installation | Only selected repositories: those that release. Adding a repository means adding it to the installation |
   | Client ID | Not secret. Stored per repository as variable `RELEASE_APP_CLIENT_ID` |
   | Private key | Environment secret `RELEASE_APP_PRIVATE_KEY` in environment `main`. The master `.pem` lives only in the user's password manager |

   Creating it is a browser step for the user. Give them this prefilled link (App names are global, so they may need another name), with `<name>` and `<login>` filled in:

   ```text
   https://github.com/settings/apps/new?name=<name>&url=https://github.com/<login>&public=false&webhook_active=false&contents=write&pull_requests=write&issues=write
   ```

   Then ask them to *Generate a private key* and save the `.pem` in their password manager, install the App on the releasing repositories (*Install App → Only select repositories*), and tell you the App name and client ID. Suggest they record both in their own private instructions so later sessions reuse the App.

   Per repository, in this order:

   1. The user adds it to the installation (*Settings → Applications → Installed GitHub Apps → Configure*).
   2. The agent creates and verifies the `main` environment (step 5).
   3. The user stores the key from their `.pem` file. Always give the full command with the file redirect, never the bare `gh secret set` form: its interactive prompt cannot take a multi-line PEM, and pasting the key into a command line exposes it in shell history and the process table. Leave `<path to .pem>` for the user to fill in; never ask for, read, or guess the file's location or content:

      ```sh
      gh secret set RELEASE_APP_PRIVATE_KEY --env main -R "$OWNER/$REPO" < "<path to .pem>"
      ```

      PowerShell has no `<` redirect; give this form there (`-LiteralPath` so brackets in the name are not wildcards, `-ErrorAction Stop` so a bad path sends nothing):

      ```powershell
      Get-Content -Raw -LiteralPath "<path to .pem>" -ErrorAction Stop | gh secret set RELEASE_APP_PRIVATE_KEY --env main -R "$OWNER/$REPO"
      ```

   4. The agent confirms `gh secret list --env main -R "$OWNER/$REPO"` lists the key, then sets the variable last (`gh variable set RELEASE_APP_CLIENT_ID -R "$OWNER/$REPO" -b <client ID>`) with the recorded client ID, never a placeholder.
   5. Switch the release workflow to `RELEASE_IDENTITY: app` in a PR, if it was on the temporary `github-token` fallback. Storing the credentials does not change the identity by itself; from then on, a missing variable or key fails the release run.

   App rules:

   - Each run mints a token for the current repository only (`create-github-app-token`'s default). Never pass broader `owner` or `repositories` inputs, and request only the permissions the step needs (`permission-*` inputs).
   - The `.pem` never enters a repository or an agent's working folder, and never appears in a command line. The user keeps the master copy in their password manager and passes the file to `gh` by redirect (step 3); a copy exported only for that step is deleted afterwards.
   - Give the App no ruleset bypass unless a specific rule requires it, and then only for that rule, such as a tag creation rule that only the release identity may pass.
   - Pin every action to a full commit SHA (`uses: owner/action@<40-hex SHA> # vX.Y.Z`), resolving each tag shown in these examples to its commit ([Actions policy](#actions-policy)); keep the job minimal, and keep the workflow clean under a workflow linter such as zizmor.
   - The key does not expire, and there is no scheduled rotation. If a key is exposed: revoke it in the App settings, generate a new one, and store it again in every repository's `main` environment.

   **Fine-grained PAT for other owners.** Creating one is a browser step for the user; no API exists. Ask them to:

   0. Confirm the user can choose the repository's owner as *Resource owner* (their own account, or an organization that allows fine-grained PATs and lets them target it). If not, ask the owner to provision the identity instead.
   1. Open *GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token*.
   2. Set *Resource owner* to the repository's owner and *Repository access* to *Only select repositories*, this repository only.
   3. Grant *Contents*, *Pull requests*, and *Issues* read/write (Metadata read is automatic).
   4. Set an expiry, and tell the user to record the expiry date in the repository, for example in `docs/releasing.md`.
   5. If the organization requires approval for fine-grained tokens, wait until the token shows as approved and active: a pending token is selected over `GITHUB_TOKEN` and then fails to write.
   6. After the `main` environment is verified (step 5), store it as an environment secret: `gh secret set RELEASE_PLEASE_TOKEN --env main -R "$OWNER/$REPO"`.
   7. Set `RELEASE_IDENTITY: pat` in the release workflow (a PR), replacing any temporary `github-token`.

   The PAT acts as the user and expires; renew it before the recorded date. Never use a classic PAT with `repo` scope.

   Creating or installing an App, adding a repository to it, and storing a key or token are credential changes: ask the user to do them, name the exact pages and commands, and set up everything else meanwhile.

   **Fail fast once an identity is chosen.** A repository that uses the App or a PAT declares it in the release workflow (for example `RELEASE_IDENTITY: app`) and fails the release run when the credential is missing, rather than silently opening the release PR as `GITHUB_TOKEN`. Remove the fallback step and `actions: write` there.

   **Fallback, only when chosen.** Use it for a repository that deliberately has no release credential, or temporarily while the user stores one. The release workflow starts the checks itself: it approves the release PR's held runs, or dispatches CI and CodeQL on the PR branch (`actions: write` on that job, `workflow_dispatch` on those workflows). That is slower and cannot auto-merge. Approved held runs keep their PR payload and report every check; dispatched runs cannot produce checks that need it (PR title, a mutation-floor guard) or satisfy code-scanning merge protection. When approval is refused and such a check is required, the release PR stays blocked until the credentials exist, so report it as blocked.
5. **The `main` environment.** Repository secrets reach any workflow pushed to any branch. Keep the App key or PAT in an environment named `main` whose only deployment policy is the repository's default branch, so only jobs running on it can read the secret. The environment keeps the name `main` whatever the default branch is called.

   ```bash
   BRANCH=$(gh api "repos/$OWNER/$REPO" -q .default_branch)
   # Inspect first; 404 means no environment yet.
   gh api "repos/$OWNER/$REPO/environments/main" \
     -q '{policy: .deployment_branch_policy, rules: [.protection_rules[].type]}'
   gh api "repos/$OWNER/$REPO/environments/main/deployment-branch-policies" \
     -q '[.branch_policies[] | .type + ":" + .name]'
   # Only after the checks below pass:
   gh api -X PUT "repos/$OWNER/$REPO/environments/main" \
     -F 'deployment_branch_policy[protected_branches]=false' \
     -F 'deployment_branch_policy[custom_branch_policies]=true'
   gh api -X POST "repos/$OWNER/$REPO/environments/main/deployment-branch-policies" \
     -f name="$BRANCH" -f type=branch
   gh api "repos/$OWNER/$REPO/environments/main/deployment-branch-policies" \
     -q '[.branch_policies[] | .type + ":" + .name]'   # must be exactly ["branch:<default branch>"]
   ```

   - If the environment already has custom branch policies on, `protected_branches` off, only a `branch_policy` protection rule, and exactly one policy `branch:<default branch>`, it is already correct: skip the PUT and POST.
   - If it exists without a branch restriction, search the repository's workflows for jobs that already use `environment: main` and the refs they run on (tags, other branches). If any would be blocked by a default-branch-only policy, stop and decide with the user before restricting it.
   - Otherwise, if it exists with any other protection rule (reviewers, wait timer), `protected_branches` on, or any other branch or tag policy, stop before any write and resolve it with the user. The PUT would change its mode, and adding a policy does not remove the others.
   - Store a key or PAT only after the read-back shows exactly the default branch.
   - Moving an existing credential: after the environment copy works, have the user delete the repository-level secret (`gh secret delete RELEASE_APP_PRIVATE_KEY -R "$OWNER/$REPO"`, or `RELEASE_PLEASE_TOKEN`) and confirm `gh secret list -R "$OWNER/$REPO"` no longer shows it. Until then the credential is not restricted.

   - Add no required reviewers or wait timer: the environment scopes secrets, it is not an approval gate.
   - Every job that mints the App token or reads the PAT declares `environment: main`. A job has one environment, so registry publish jobs keep their own (`pypi`, `crates-io`).
   - Registry environments (`pypi`, `crates-io`) serve only release tag runs, so each gets exactly one custom policy, `tag:v*` (`gh api -X POST "repos/$OWNER/$REPO/environments/<env>/deployment-branch-policies" -f name='v*' -f type=tag`), read back the same way. First check the tag rulesets: they must restrict creating `v*` tags to the release App and block updating or deleting them, every existing `v*` tag must point at a merged release commit on the default branch, and no pending or re-runnable tag run may come from another commit. Then, after confirming no other workflow deploys to that environment from a branch (search the workflows for `environment: <env>`; if one does, stop and decide with the user), make `tag:v*` the only policy: read the environment (`gh api "repos/$OWNER/$REPO/environments/<env>"`), PUT `deployment_branch_policy` to `{"protected_branches":false,"custom_branch_policies":true}` if it is not already, add the tag policy, delete every other policy (`gh api "repos/$OWNER/$REPO/environments/<env>/deployment-branch-policies"` lists their ids), read the list back as exactly `tag:v*`.
   - When reporting the tag policy, say that it is safe only because of that tag protection (creation limited to the release identity, existing `v*` tags immutable); never present `tag:v*` as safe on its own.
   - The creation rule's bypass must be exactly the release identity: the App, or for a PAT a role or team that only the PAT's account holds; a `github-token` repository cannot meet this. When any of that is missing, set up or report the rulesets first: without them any writer could publish a commit by tagging it, and a required reviewer does not change that. Until then the repository cannot publish.
   - Add no Actions policy (*Settings → Actions → Policies*) that limits who may start `release.yml`; remove one that exists (see [Actions policy](#actions-policy)). The App starts the run its merge triggers and the tag run its tag triggers, and GitHub refuses those runs at startup ("Actor is not allowed to trigger Actions workflows") when a policy does not match them.
   - Keep `RELEASE_APP_CLIENT_ID` a repository variable. A job that forgets the environment then fails at the token step, and the identity check fails a run where the variable is missing.
   - Each run of such a job records a deployment to `main`; that is expected.
   - Private repositories may need a paid plan for environment secrets. If the environment is unavailable, offer an upgrade or the `GITHUB_TOKEN` fallback. Never store a shared App key as a repository secret: workflows on any branch could read it, and it mints tokens for every repository in the installation. A repository secret is acceptable only for a credential that cannot act outside this repository, such as a repository-scoped PAT, and only if the user accepts it explicitly.
6. **Verify.** Use a qualifying push to the default branch (Release Please runs only there, so a manual dispatch proves nothing). Confirm the token step succeeded, and that the release PR's newest head revision was pushed by the chosen identity (the App's `<app-slug>[bot]` account, or the PAT's user) and its required checks report without approval or dispatch. PR authorship proves the identity only when this run created the PR; updating an existing PR keeps its original author. A saved setting is not proof.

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
| A review request on every bot PR | A catch-all `CODEOWNERS` entry (`* @owner`) | In a repository with one maintainer, add no catch-all `CODEOWNERS` entry, and remove an existing one once code-owner review is known not to be required: check rulesets and classic branch protection (commands above), or take the user's word for it. Remove it without asking further when both rulesets and classic protection show the requirement off, or the user confirms it is off. Say which check or user confirmation the removal relies on. If neither is available, ask the user to confirm before removing it; removing it while the requirement is on drops required review for the paths it owned |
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
