# GitHub release identity and environments

How release and bot workflows on GitHub open pull requests, which credential they use, and the environments that hold it. This is a profile, not permission: creating or storing credentials and changing settings need the user's authorization.

1. [Repository setting](#1-repository-setting) and [job permissions](#2-job-permissions), plus the [organization policy](#3-organization-policy) that can block them.
2. [Release identity](#4-release-identity-chosen-by-owner): the user's App, a fine-grained PAT, or the `GITHUB_TOKEN` fallback.
3. [Environments](#5-the-main-environment): `main` for the credential, and `tag:v*` for registries.
4. [Release, publishing, and other sensitive jobs](#6-release-publishing-and-other-sensitive-jobs): artifacts, registry trust, and permissions.
5. [Verify](#7-verify).

Release Please, dependency bumpers, and similar bots open PRs from Actions. GitHub blocks this by default, so a new repository fails with `GitHub Actions is not permitted to create or approve pull requests`. Configure it during setup instead of opening those PRs by hand.

## 1. Repository setting

Enable *Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests*. Keep the default token read-only; grant writes per job.

```bash
gh api -X PUT "repos/$OWNER/$REPO/actions/permissions/workflow" \
  -f default_workflow_permissions=read \
  -F can_approve_pull_request_reviews=true
gh api "repos/$OWNER/$REPO/actions/permissions/workflow"   # read back
```

`can_approve_pull_request_reviews` is the API name for the create-and-approve checkbox. It needs repository admin. Approval stays harmless under this profile because mandatory approvals are 0; never use it to satisfy a required review.

## 2. Job permissions

Grant only the PR-opening job `contents: write` and `pull-requests: write` (add `issues: write` when the tool manages labels, as Release Please does). A job that reads the release key or PAT declares `environment: main` (step 5).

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

## 3. Organization policy

If the PUT returns `409` or the checkbox is greyed out, the organization or enterprise disables it. Ask an org owner to allow it (*Organization settings → Actions → General → Workflow permissions*), or rely on the App token or PAT from step 4, which this setting does not restrict. Do not report the setup complete while the PR path is blocked.

## 4. Release identity, chosen by owner

PRs and pushes made with `GITHUB_TOKEN` start no workflows, so the release PR gets no checks and the release merge would not run the release workflow. A GitHub App token or a fine-grained PAT fixes both: the release PR gets real PR events (so PR-title and code-scanning gates report), and the identity can arm auto-merge on it. Read the owner first:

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
- Pin every action to a full commit SHA (`uses: owner/action@<40-hex SHA> # vX.Y.Z`), resolving each tag shown in these examples to its commit ([Actions policy](github-actions-policy.md)); keep the job minimal, and keep the workflow clean under a workflow linter such as zizmor.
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

## 5. The `main` environment

Repository secrets reach any workflow pushed to any branch. Keep the App key or PAT in an environment named `main` whose only deployment policy is the repository's default branch, so only jobs running on it can read the secret. The environment keeps the name `main` whatever the default branch is called.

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
- Add no Actions policy (*Settings → Actions → Policies*) that limits who may start `release.yml`; remove one that exists (see [Actions policy](github-actions-policy.md)). The App starts the run its merge triggers and the tag run its tag triggers, and GitHub refuses those runs at startup ("Actor is not allowed to trigger Actions workflows") when a policy does not match them.
- Keep `RELEASE_APP_CLIENT_ID` a repository variable. A job that forgets the environment then fails at the token step, and the identity check fails a run where the variable is missing.
- Each run of such a job records a deployment to `main`; that is expected.
- Private repositories may need a paid plan for environment secrets. If the environment is unavailable, offer an upgrade or the `GITHUB_TOKEN` fallback. Never store a shared App key as a repository secret: workflows on any branch could read it, and it mints tokens for every repository in the installation. A repository secret is acceptable only for a credential that cannot act outside this repository, such as a repository-scoped PAT, and only if the user accepts it explicitly.

### Registry environments

Registry environments (`pypi`, `crates-io`) serve only release tag runs, so each gets exactly one custom policy, `tag:v*`.

1. Check the tag rulesets. They must restrict creating `v*` tags to the release identity and block updating or deleting them, every existing `v*` tag must point at a merged release commit on the default branch, and no pending or re-runnable tag run may come from another commit.
2. Search the workflows for `environment: <env>`. If one deploys there from a branch, stop and decide with the user.
3. Read the environment, then make `tag:v*` its only policy:

   ```bash
   gh api "repos/$OWNER/$REPO/environments/<env>"   # 404 means no environment yet
   # The PUT resets protection rules it does not name. Skip it when
   # custom_branch_policies is already true. If the environment has reviewers, a
   # wait timer, or any other rule, stop and ask the user before running it.
   gh api -X PUT "repos/$OWNER/$REPO/environments/<env>" \
     -F 'deployment_branch_policy[protected_branches]=false' \
     -F 'deployment_branch_policy[custom_branch_policies]=true'
   gh api -X POST "repos/$OWNER/$REPO/environments/<env>/deployment-branch-policies" -f name='v*' -f type=tag
   gh api "repos/$OWNER/$REPO/environments/<env>/deployment-branch-policies" \
     -q '.branch_policies[] | "\(.id) \(.type):\(.name)"'
   # Delete every other policy by id, then list again: exactly tag:v* must remain.
   gh api -X DELETE "repos/$OWNER/$REPO/environments/<env>/deployment-branch-policies/<id>"
   ```

- When reporting the tag policy, say that it is safe only because of that tag protection (creation limited to the release identity, existing `v*` tags immutable); never present `tag:v*` as safe on its own.
- The creation rule's bypass must be exactly the release identity: the App, or for a PAT a role or team that only the PAT's account holds; a `github-token` repository cannot meet this. When any of that is missing, set up or report the rulesets first: without them any writer could publish a commit by tagging it, and a required reviewer does not change that. Until then the repository cannot publish.

## 6. Release, publishing, and other sensitive jobs

- Choose a reproducible automatic release trigger for verified source, such as the project's version/tag policy. A dispatch button is not the default approval gate. Do not add required environment reviewers unless an explicit project requirement calls for them; preserve already-required approvals until authorized to change them.
- Publish the tested artifacts associated with the verified source revision. Check artifact hashes and provenance against the expected repository, workflow identity, revision, and artifact; provenance does not replace functional/package tests.
- Prefer registry-supported OIDC trusted publishing over long-lived upload secrets. Bind trust narrowly to the approved repository, workflow, and registry project, plus environment/ref constraints where supported. Confirm actual registry trust before publishing.
- Grant `id-token: write` only to the publishing/attestation job that needs it. Give release, attestation, security-upload, and repository writes only their required scopes. Keep ordinary checks read-only; do not grant broad permissions globally.
- Use reviewed, pinned actions and supported publisher versions. Keep privileged jobs isolated from untrusted PR code, artifacts, and inputs; never run untrusted checkout code with sensitive tokens merely to obtain a check result.

## 7. Verify

Use a qualifying push to the default branch (Release Please runs only there, so a manual dispatch proves nothing). Confirm the token step succeeded, and that the release PR's newest head revision was pushed by the chosen identity (the App's `<app-slug>[bot]` account, or the PAT's user) and its required checks report without approval or dispatch. PR authorship proves the identity only when this run created the PR; updating an existing PR keeps its original author. A saved setting is not proof.
