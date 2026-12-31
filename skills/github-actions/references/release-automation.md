# Release Automation Reference

Release Please workflow, attestation, and recovery. The build and publish steps for each ecosystem are in release-ecosystems.md.

Contents: Model, Configuration, Workflow (the full YAML, then notes), Checks on the Release PR, Release Latency, Deployment, Artifact Attestation, Artifact Retention, Recovery, Tag Protection.

## Model

1. Every push to the default branch runs Release Please. It opens or updates one release PR (`chore: release X.Y.Z`) that bumps version files and writes `CHANGELOG.md` from Conventional Commits.
2. Required checks run on the release PR like any other PR.
3. Merging the release PR makes the default-branch run create the `vX.Y.Z` tag and a draft GitHub Release with the release identity.
4. The same merge starts CI on the default branch, on the commit the tag names. That run is the release's test evidence.
5. The tag push starts a run on the tag. It first waits for that CI run to pass, and stops when it did not. Its ref and commit are the tag's, so it then builds once from exactly the tagged commit, verifies the installed artifact, attests provenance, attaches files, and publishes. Default-branch runs never build or publish.

The release PR is the batching point and the release decision. An agent may merge it like any other green PR; no dispatch button or environment reviewer is the default gate. All release changes flow through PRs, so no ruleset bypass is needed for the release workflow.

## Configuration

`release-please-config.json`:

```json
{
  "$schema": "https://raw.githubusercontent.com/googleapis/release-please/main/schemas/config.json",
  "release-type": "python",
  "bump-minor-pre-major": true,
  "include-component-in-tag": false,
  "include-v-in-tag": true,
  "pull-request-title-pattern": "chore: release ${version}",
  "draft": true,
  "force-tag-creation": true,
  "packages": {
    ".": {
      "package-name": "example",
      "changelog-path": "CHANGELOG.md"
    }
  },
  "changelog-sections": [
    { "type": "feat", "section": "Features" },
    { "type": "fix", "section": "Bug Fixes" },
    { "type": "perf", "section": "Performance" },
    { "type": "revert", "section": "Reverts" },
    { "type": "docs", "section": "Documentation", "hidden": true },
    { "type": "build", "section": "Build System", "hidden": true },
    { "type": "ci", "section": "Continuous Integration", "hidden": true },
    { "type": "refactor", "section": "Refactoring", "hidden": true },
    { "type": "test", "section": "Tests", "hidden": true },
    { "type": "chore", "section": "Miscellaneous", "hidden": true }
  ]
}
```

`.release-please-manifest.json` holds the current version: `{ ".": "0.1.0" }`.

- Pick `release-type` for the ecosystem (`python`, `node`, `rust`, `maven`, `go`, `simple`). For Gradle, use `simple` or `java` with the version in `gradle.properties` as an `extra-files` entry. Use `extra-files` for any other file that carries the version, such as a lockfile entry:

  ```json
  "extra-files": [
    { "type": "toml", "path": "uv.lock", "jsonpath": "$.package[?(@.name.value=='example')].version" }
  ]
  ```

- `pull-request-title-pattern` keeps the release PR title valid for the PR-title check.
- `draft` with `force-tag-creation` makes Release Please create the tag and a draft release. The workflow attaches files and then publishes the release, which works with immutable releases (they reject assets added after publication). Check both keys against the installed release-please version.
- Any type without `"hidden": true` cuts a release. Keep `docs` hidden: documentation changes then ship with the next `feat` or `fix`, and only breaking ones appear in the changelog.
- Release Please owns `CHANGELOG.md`. Do not hand-edit released entries or keep an `[Unreleased]` section.
- Force a version with a commit footer `Release-As: 1.0.0`.

## Workflow

```yaml
name: Release

on:
  push:
    branches: [main]   # the repository's default branch: Release Please
    tags: ['v*']       # a release tag: build and publish that release
  # Recovery only: run from an existing release tag
  # (`gh workflow run release.yml --ref vX.Y.Z`) to rebuild and attach its files.
  # It never creates a tag or a release.
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  # Default-branch runs share one queue; each tag gets its own, so a later
  # push never replaces a pending release.
  group: release-${{ github.ref_name }}
  cancel-in-progress: false

env:
  # Workflow files whose checks the release PR needs. Each must accept
  # workflow_dispatch unless it only runs on pull_request (see below).
  REQUIRED_WORKFLOWS: ci.yml codeql.yml pr-title.yml
  # Identity that opens and merges the release PR: app, pat, or github-token
  # (see "Checks on the Release PR"). With app or pat, a missing credential
  # fails the run instead of silently releasing as GITHUB_TOKEN.
  RELEASE_IDENTITY: app

jobs:
  release-please:
    name: Version and changelog
    if: >-
      github.event_name == 'push' && github.ref_type == 'branch' &&
      github.ref_name == github.event.repository.default_branch
    runs-on: ubuntu-latest
    timeout-minutes: 15
    # Holds RELEASE_APP_PRIVATE_KEY or RELEASE_PLEASE_TOKEN; its branch policy
    # releases them only to default-branch runs. No reviewers.
    environment: main
    permissions:
      # actions: write      # only with RELEASE_IDENTITY github-token: start the PR's checks and the tag run
      contents: write
      pull-requests: write
      issues: write         # release labels
    steps:
      # Every attempt, re-runs included: an older commit's run would write with
      # that commit's workflow against today's default branch.
      - name: Require the current default branch
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          tip=$(gh api "repos/$GITHUB_REPOSITORY/branches/$GITHUB_REF_NAME" --jq .commit.sha)
          [ "$tip" = "$GITHUB_SHA" ] || { echo "::error::$GITHUB_REF_NAME moved to $tip; run the workflow for that commit"; exit 1; }
      # Default identity: a GitHub App (see "Checks on the Release PR").
      - id: app-token
        if: env.RELEASE_IDENTITY == 'app'
        uses: actions/create-github-app-token@v3
        with:
          client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
          private-key: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}
          permission-contents: write
          permission-pull-requests: write
          permission-issues: write
      # Exactly the declared credential is available: the token chains below
      # then always resolve to it, and GITHUB_TOKEN is used only when declared.
      - name: Require the release identity
        env:
          APP_TOKEN: ${{ steps.app-token.outputs.token }}
          PAT: ${{ secrets.RELEASE_PLEASE_TOKEN }}
        run: |
          case "$RELEASE_IDENTITY" in
            app)
              if [ -z "$APP_TOKEN" ]; then
                echo "::error::release App not configured: set repository variable RELEASE_APP_CLIENT_ID and secret RELEASE_APP_PRIVATE_KEY in environment main"
                exit 1
              fi ;;
            pat)
              if [ -z "$PAT" ]; then
                echo "::error::RELEASE_PLEASE_TOKEN not configured: store it as a secret in environment main"
                exit 1
              fi ;;
            github-token)
              if [ -n "$PAT" ]; then
                echo "::error::RELEASE_PLEASE_TOKEN is set; declare RELEASE_IDENTITY pat or delete the secret"
                exit 1
              fi ;;
            *)
              echo "::error::RELEASE_IDENTITY must be app, pat, or github-token"
              exit 1 ;;
          esac
      - id: release
        uses: googleapis/release-please-action@v5
        with:
          token: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN || secrets.GITHUB_TOKEN }}
          config-file: release-please-config.json
          manifest-file: .release-please-manifest.json
      # A tag created by the App or PAT starts the tag run by itself. One created
      # with GITHUB_TOKEN starts nothing, so dispatch the run on the tag.
      - name: Start the tag run
        if: steps.release.outputs.release_created == 'true' && env.RELEASE_IDENTITY == 'github-token'
        env:
          GH_TOKEN: ${{ github.token }}
          TAG: ${{ steps.release.outputs.tag_name }}
        run: gh workflow run release.yml --repo "$GITHUB_REPOSITORY" --ref "$TAG"
      # Runs even when this push also created a release: one invocation can
      # release and open the next release PR.
      - name: Find the release PR and bring it up to date
        id: pr
        env:
          GH_TOKEN: ${{ github.token }}
          # Same identity that opened the PR, so a branch update keeps PR events.
          PR_TOKEN: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN || secrets.GITHUB_TOKEN }}
          CREATED_PR: ${{ steps.release.outputs.pr }}
          BASE: ${{ github.event.repository.default_branch }}
        run: |
          repo=$GITHUB_REPOSITORY
          # Prefer the PR Release Please just reported; otherwise find the one
          # open release PR from this repository into the default branch.
          number=$(jq -r 'select(type == "object") | .number // empty' <<< "${CREATED_PR:-null}" 2>/dev/null || true)
          if [ -z "$number" ]; then
            number=$(gh pr list --repo "$repo" --state open --base "$BASE" --label "autorelease: pending" \
              --json number,headRefName,isCrossRepository \
              --jq '[.[] | select(.isCrossRepository | not) | select(.headRefName | startswith("release-please--"))] | .[0].number // empty')
          fi
          [ -z "$number" ] && { echo "No open release PR"; exit 0; }
          branch=$(gh api "repos/$repo/pulls/$number" --jq .head.ref)
          # A push with nothing releasable leaves the PR on an older base.
          if [ "$(gh api "repos/$repo/compare/$branch...$GITHUB_SHA" --jq .ahead_by)" != "0" ]; then
            GH_TOKEN=$PR_TOKEN gh api -X PUT "repos/$repo/pulls/$number/update-branch" --silent
            sleep 15
          fi
          { echo "number=$number"; echo "branch=$branch"; } >> "$GITHUB_OUTPUT"
      # RELEASE_IDENTITY github-token only: its PR events start no workflows.
      # Delete this step (and actions: write) in repositories that use app or pat.
      - name: Run required checks on the release PR
        if: steps.pr.outputs.number != '' && env.RELEASE_IDENTITY == 'github-token'
        env:
          GH_TOKEN: ${{ github.token }}
          NUMBER: ${{ steps.pr.outputs.number }}
          BRANCH: ${{ steps.pr.outputs.branch }}
        run: |
          repo=$GITHUB_REPOSITORY
          sha=$(gh api "repos/$repo/pulls/$NUMBER" --jq .head.sha)
          failed=0
          for wf in $REQUIRED_WORKFLOWS; do
            started=false
            for _ in $(seq 1 12); do
              runs=$(gh run list --repo "$repo" --workflow "$wf" --commit "$sha" \
                --json databaseId,status,conclusion,headBranch --jq "[.[] | select(.headBranch == \"$BRANCH\")]")
              # A held run reports action_required as its conclusion.
              held=$(jq -r '.[] | select(.conclusion == "action_required" or .status == "action_required") | .databaseId' <<< "$runs")
              rejected=false
              for id in $held; do
                gh api -X POST "repos/$repo/actions/runs/$id/approve" || rejected=true
              done
              if [ "$rejected" = true ]; then break; fi   # fall back to dispatch
              if [ "$(jq length <<< "$runs")" != "0" ]; then started=true; [ -z "$held" ] && break; fi
              sleep 10
            done
            if [ "$started" = false ]; then
              # Refused for a workflow that only runs on pull_request, such as pr-title.yml.
              gh workflow run "$wf" --repo "$repo" --ref "$BRANCH" ||
                { echo "::error::$wf did not start; its check blocks the release PR"; failed=1; }
            fi
          done
          exit "$failed"
      # Opt-in: the release PR merges itself once its required checks pass.
      # Needs the App or PAT: a merge made with GITHUB_TOKEN would not start
      # this workflow, so nothing would build the release.
      - name: Arm auto-merge on the release PR
        if: >-
          steps.pr.outputs.number != '' && vars.RELEASE_AUTO_MERGE == 'true' &&
          env.RELEASE_IDENTITY != 'github-token'
        # Optional: a failure here must not fail the job that gates this run's release.
        continue-on-error: true
        env:
          BOT_TOKEN: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN }}
          NUMBER: ${{ steps.pr.outputs.number }}
        run: |
          export GH_TOKEN=$BOT_TOKEN
          # Use a linear merge method the repository allows.
          method=$(gh api "repos/$GITHUB_REPOSITORY" --jq 'if .allow_squash_merge then "--squash" elif .allow_rebase_merge then "--rebase" else "" end')
          [ -z "$method" ] && { echo "::warning::Neither squash nor rebase merging is enabled"; exit 0; }
          # Arm only for the head this run saw. A later push by a writer keeps auto-merge
          # armed, so only the release identity may write the branch (see Tag Protection).
          HEAD_SHA=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$NUMBER" --jq .head.sha)
          gh pr merge "$NUMBER" --repo "$GITHUB_REPOSITORY" --auto --match-head-commit "$HEAD_SHA" "$method"

  # Nothing is built or published until CI has passed on exactly this commit. The
  # release PR's merge already started that run on the default branch.
  require-ci:
    name: CI passed on this commit
    if: github.ref_type == 'tag'
    runs-on: ubuntu-latest
    timeout-minutes: 60   # above CI's longest run
    permissions:
      actions: read
    steps:
      - name: Wait for CI on this commit
        env:
          GH_TOKEN: ${{ github.token }}
          DEFAULT_BRANCH: ${{ github.event.repository.default_branch }}
          WORKFLOW: ci.yml
        run: |
          retry="rerun its failed jobs, or run 'gh workflow run $WORKFLOW --ref $GITHUB_REF_NAME', then rerun this job"
          while :; do
            # Only the default branch's push run counts, or a recovery dispatch on it or on
            # this tag. Other branches and pull requests may skip jobs on the same commit.
            if runs=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/$WORKFLOW/runs?head_sha=$GITHUB_SHA&per_page=100" \
              --jq '[.workflow_runs[]
                | select((.event == "push" and .head_branch == env.DEFAULT_BRANCH)
                    or (.event == "workflow_dispatch" and (.head_branch == env.DEFAULT_BRANCH or .head_branch == env.GITHUB_REF_NAME)))
                | {status, conclusion}]'); then
              if jq -e 'any(.status == "completed" and .conclusion == "success")' <<< "$runs" > /dev/null; then exit 0; fi
              # A push can take a few minutes to show up as a run.
              if jq -e 'length == 0' <<< "$runs" > /dev/null; then
                [ "$SECONDS" -lt 300 ] || { echo "::error::$WORKFLOW never ran on $GITHUB_SHA; $retry"; exit 1; }
              elif jq -e 'all(.status == "completed")' <<< "$runs" > /dev/null; then
                echo "::error::$WORKFLOW did not pass on $GITHUB_SHA; $retry"; exit 1
              fi
            fi
            sleep 15
          done

  build:
    name: Build and verify
    # The tag push, or a recovery dispatch on the tag: github.sha is the tag's commit.
    if: github.ref_type == 'tag'
    needs: require-ci
    runs-on: ubuntu-latest
    timeout-minutes: 15
    permissions:
      contents: read
    outputs:
      tag: ${{ steps.tag.outputs.tag }}
      sha: ${{ steps.tag.outputs.sha }}
      version: ${{ steps.tag.outputs.version }}
    steps:
      - name: Check the release tag
        id: tag
        env:
          GH_TOKEN: ${{ github.token }}
          BASE: ${{ github.event.repository.default_branch }}
        run: |
          tag=$GITHUB_REF_NAME
          [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$ ]] || { echo "::error::Not a release tag: $tag"; exit 1; }
          # Only a commit already on the default branch is released.
          status=$(gh api "repos/$GITHUB_REPOSITORY/compare/$GITHUB_SHA...$BASE" --jq .status)
          [[ "$status" == ahead || "$status" == identical ]] || { echo "::error::$tag is not on $BASE"; exit 1; }
          { echo "tag=$tag"; echo "sha=$GITHUB_SHA"; echo "version=${tag#v}"; } >> "$GITHUB_OUTPUT"
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      # INSERT: ecosystem build into release-files/, a check that the artifact
      # version equals steps.tag.outputs.version, and a smoke test of the
      # installed artifact.
      - uses: actions/upload-artifact@v7
        with:
          name: release-files
          path: release-files/
          if-no-files-found: error

  github-release:
    name: Attest, attach, and publish the release
    needs: build
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: write
      id-token: write
      attestations: write
    steps:
      # Release Please creates the draft release just after the tag, and drafts
      # are visible only with write access.
      - name: Wait for the release
        env:
          GH_TOKEN: ${{ github.token }}
          TAG: ${{ needs.build.outputs.tag }}
        run: |
          for _ in $(seq 1 18); do
            gh release view "$TAG" --repo "$GITHUB_REPOSITORY" > /dev/null 2>&1 && exit 0
            sleep 10
          done
          echo "::error::No release for $TAG"; exit 1
      - uses: actions/download-artifact@v8
        with:
          name: release-files
          path: release-files/
      - uses: actions/attest-build-provenance@v4
        with:
          subject-path: release-files/*
      - name: Attach files, keeping any already attached
        env:
          GH_TOKEN: ${{ github.token }}
          TAG: ${{ needs.build.outputs.tag }}
        run: |
          # The tag endpoint hides drafts; read the release by id for asset ids and states.
          id=$(gh release view "$TAG" --repo "$GITHUB_REPOSITORY" --json databaseId --jq .databaseId)
          assets=$(gh api "repos/$GITHUB_REPOSITORY/releases/$id" --jq '.assets')
          for f in release-files/*; do
            name=$(basename "$f")
            # Remove an empty placeholder left by a failed upload, then upload again.
            for asset in $(jq -r --arg n "$name" '.[] | select(.name == $n and .state != "uploaded") | .id' <<< "$assets"); do
              gh api -X DELETE "repos/$GITHUB_REPOSITORY/releases/assets/$asset"
            done
            have=$(jq -r --arg n "$name" '.[] | select(.name == $n and .state == "uploaded") | .digest // empty' <<< "$assets")
            want="sha256:$(sha256sum "$f" | cut -d' ' -f1)"
            if [ -z "$have" ]; then
              gh release upload "$TAG" "$f" --repo "$GITHUB_REPOSITORY"
            elif [ "$have" != "$want" ]; then
              echo "::error::$name differs from the attached asset; ship a new patch release"; exit 1
            fi
          done
      - name: Publish the draft release
        env:
          GH_TOKEN: ${{ github.token }}
          TAG: ${{ needs.build.outputs.tag }}
        run: |
          pre=false; [[ "$TAG" == *-* ]] && pre=true   # v1.2.3-rc.1 is a prerelease
          read -r draft id < <(gh release view "$TAG" --repo "$GITHUB_REPOSITORY" \
            --json isDraft,databaseId --jq '"\(.isDraft) \(.databaseId)"')
          if [ "$draft" = true ]; then
            # make_latest=legacy: a late recovery of an older tag does not become Latest.
            gh api -X PATCH "repos/$GITHUB_REPOSITORY/releases/$id" \
              -F draft=false -F prerelease="$pre" -f make_latest=legacy > /dev/null
          fi

  # INSERT: one publish job per registry, each with
  # `needs: [build, github-release]`, its registry environment,
  # and its own permissions. Registry versions are immutable, so nothing
  # publishes until attestation and attachment succeed.
```

### Notes

- Only tag runs build and publish. The tag push starts them on exactly the tagged commit, so the workflow ref, commit, and provenance all name the tag, whatever else lands on the default branch meanwhile. A recovery dispatch on the tag (`--ref vX.Y.Z`) is the same run. Never dispatch recovery from a branch with the tag as an input.
- **Test evidence.** The tag run neither repeats the test suite nor builds without it: `require-ci` accepts only a successful CI run on exactly the tagged commit, from the default-branch push or a recovery dispatch; a run from another branch on the same commit does not count. It reads the run's conclusion, so it cannot see a skipped job. It relies on the CI rules: CI runs on every default-branch push with no `paths` filter, runs every test job on that push and on `workflow_dispatch` from any ref (only pull requests may skip jobs, so never limit a test job to `push` or to the default branch), never cancels or replaces a default-branch run (`group` ends in `github.run_id` outside PRs), does not run on tag pushes, and accepts `workflow_dispatch` for recovery. Do not accept the release PR's CI instead: it tested a merge commit, it may have skipped jobs, and it may have passed only on a rerun while the default branch then failed. A job that uses `always()` or `!cancelled()` in its `if` must list the gate in its own `needs` and check its result. An owner with several repositories can share this gate as a reusable workflow, next to the Release Please job; build, attest, attach, and publish jobs stay in each repository.
- The tag run's actor is the release identity (the App's bot, or the PAT's user; with `github-token`, `github-actions[bot]`, through the dispatch). Don't limit who may start `release.yml` with an Actions actor policy: GitHub can refuse the App's runs at startup even when the App is listed.
- A tag run loads `release.yml` from the tagged commit, so its own checks protect nothing on their own: the tag rulesets below are what limit tag runs to tags the release identity created. `build`'s check that the tag is on the default branch, and the artifact version check, only catch mistakes.
- Migrating from a workflow that built in the default-branch run: the first release tagged on a commit whose `release.yml` lacks `push: tags` starts no tag run. Merge the new workflow before the next release PR. Otherwise dispatch that release on its tag (`gh workflow run release.yml --ref vX.Y.Z`) only if the tagged workflow accepts `workflow_dispatch` and builds on tag refs; if not, ship a new patch release.
- An owner with several repositories can move the default-branch job (App token, Release Please, release PR upkeep, auto-merge) into one shared reusable workflow that each repository calls, pinned by SHA like an action. Its contract:
  - Secrets: the caller passes the App key by name (`RELEASE_APP_PRIVATE_KEY: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}`), never `secrets: inherit`; the shared workflow declares it under `on.workflow_call.secrets`. A calling job cannot declare `environment:`, so the shared workflow's token job also declares `environment: main`, and the key stored there is the value it reads. Do all three: `environment: main` on the shared job does not replace the by-name mapping and the `workflow_call.secrets` declaration, which make the secret part of the workflow's contract and let it fail fast when a caller forgets it.
  - Values: workflow-level `env` does not reach a called workflow. Pass the client id, identity, and auto-merge switch as declared `inputs`, and keep `RELEASE_IDENTITY`-style settings inside the shared workflow or its inputs.
  - Permissions: a called workflow cannot raise the caller's `GITHUB_TOKEN`. The calling job grants every permission the shared jobs request (with an App token doing the writes, `contents: read` and `pull-requests: read`); a write the caller does not grant fails validation.
  - Keep the tag run's build and publish jobs in each repository: registry trusted publishing (PyPI, npm) binds to the calling workflow file and environment, and build steps differ per ecosystem.
  - Each repository's caller job, the whole contract in one place:

    ```yaml
    release-please:
      if: github.event_name == 'push' && github.ref == 'refs/heads/main'
      uses: OWNER/workflows/.github/workflows/release-please.yml@<full commit SHA> # vX.Y.Z
      permissions:
        contents: read
        pull-requests: read
      with:
        app-client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
        auto-merge: ${{ vars.RELEASE_AUTO_MERGE == 'true' }}
      secrets:
        RELEASE_APP_PRIVATE_KEY: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}
    ```

- Choose the release identity before setting up publishing: the tag-creation rule must let exactly that identity through (see Tag Protection).
- Build once, from the tag commit, and publish those exact files. Never rebuild per registry. Cargo and Gradle publish commands build their own upload: see Registries That Package From Source in [release-ecosystems.md](release-ecosystems.md). A rebuild never replaces an attached asset: identical files are skipped and a different digest stops the run.
- Verify the distributable, not the source tree: install the built artifact in a clean environment and run one essential command.
- Gate a registry job on a repository variable (for example `vars.PYPI_PUBLISH == 'true'`) when publishing must start later than tagging. It pauses publishing without editing the workflow.
- Registry environments (`pypi`, `crates-io`, `npm`) serve only tag runs, so their deployment policy is the single custom policy `tag:v*`. It is safe only with both tag rulesets below active and every existing `v*` tag pointing at a merged release commit on the default branch, with no pending or re-runnable tag run from another commit (the rulesets do not vouch for tags or runs made before them). Without them, any writer could tag a commit and publish it: set them up before the first release. A required reviewer does not replace them. The `main` environment stays default-branch only; tag runs never read it.

## Checks on the Release PR

Events created with `GITHUB_TOKEN` start no workflows, so a release PR opened with it gets no required checks, and a merge made with it does not start the release run. `RELEASE_IDENTITY` declares the identity the repository relies on; Release Please uses the first credential configured:

| Identity | Setup | Result |
| --- | --- | --- |
| GitHub App token (default for the user's own repositories) | Repository variable `RELEASE_APP_CLIENT_ID` and secret `RELEASE_APP_PRIVATE_KEY` in environment `main`, for the user's App installed on this repository (Contents, Pull requests, Issues: read/write). One App serves only repositories with the same trusted maintainers: its key can mint tokens for every repository in the installation | Normal PR events: every check starts at once, including PR-title and code-scanning gates. Can arm auto-merge. The only identity that can bypass a tag creation rule |
| Fine-grained PAT (default for other owners) | `RELEASE_PLEASE_TOKEN` secret in environment `main`, scoped to this repository | Normal PR events and auto-merge; expires, so record the expiry |
| `GITHUB_TOKEN` (only with `RELEASE_IDENTITY: github-token`) | Nothing; uncomment `actions: write` | The step above approves held runs, which keep their PR payload and report every check, or else dispatches each required workflow on the PR branch. Dispatched runs cannot produce checks that need the PR payload (PR title, mutation-floor guard) or satisfy code-scanning protection. Slower, needs `actions: write` and `workflow_dispatch` on those workflows, no auto-merge |

- Keep the key or PAT in an environment named `main` whose deployment branches are limited to the default branch, never as a repository secret: repository secrets reach workflows pushed to any branch. Every job that uses them declares `environment: main`; publish jobs keep their registry environment, since a job has one. The client ID stays a repository variable, so a job missing the environment fails at the token step instead of silently falling back. Each run records a deployment to `main`, which is expected. Tag runs skip this job, so its branch policy does not block them.
- **Fail fast.** The App token is minted only for `app`, and the "Require the release identity" step fails the run unless exactly the declared credential is available: a missing App token or PAT (variable unset, secret absent, job outside the environment), or a leftover PAT under `github-token`. The token chains then always resolve to the declared identity, and a broken setup shows as a red Release run instead of a release PR that never gets its checks. Auto-merge is never armed under `github-token`. Drop the fallback step and `actions: write` from such repositories. Choose `github-token` only for a repository that deliberately runs without a release credential.
- Installing the App and storing its key are credential changes for the user. Set up the workflow first and report the missing App. Until it exists, either let the Release run fail (nothing releases) or set `github-token` temporarily, which keeps releases moving when the held runs can be approved, or when every required check accepts `workflow_dispatch`. Otherwise a check that needs the PR payload or code-scanning protection blocks the release PR until the App or a PAT exists. Switch back to `app` or `pat` once the credential is stored.
- List every required workflow in `REQUIRED_WORKFLOWS`. The approve endpoint is meant for fork PRs and may be refused for a same-repository PR; the step then dispatches.
- After the run, confirm on the release PR that every required check reported. Missing checks block the merge; report them rather than bypassing.
- With `github-token`, the repository must also allow Actions to create pull requests (*Settings → Actions → General → Workflow permissions*). That setting belongs to repository setup; verify it and report it when missing.

## Release Latency

- **Identity.** The App token removes the fallback's polling and dispatched duplicate runs.
- **Auto-merge.** With `vars.RELEASE_AUTO_MERGE == 'true'` and an App or PAT, the release job arms auto-merge on its PR, so every releasable change ships once checks pass instead of when someone notices the release PR. Pushes that land before the checks finish still batch into the same release. The repository must allow auto-merge. Leave the variable unset where a person decides when to release.
- **Merging identity.** Prefer `RELEASE_AUTO_MERGE` with the App token, so the App merges release PRs. A merge made as the user subscribes them to the PR, and Release Please's "Created releases" comment then emails them. That includes auto-merge armed with a fine-grained PAT, which acts as the user, and an agent merging with the user's credentials.
- **Parallel native builds.** Go and Python build every target from one Linux runner; keep those in `build`. When targets need native runners (Windows or macOS installers, Rust targets without cross-compilation), keep the tag check in `build` and add a matrix job that needs it, keeps the default checkout (`github.sha`, the tag's commit; checking out a job output trips code scanning's untrusted-checkout rule), and uploads `release-files-<target>` whose file names carry the target (`tool-linux-amd64`, not `tool`), since `merge-multiple` silently overwrites same-named files. `github-release` then needs both, adds `needs.<matrix job>.result == 'success'` to its `if` (so one failed target never publishes a partial release), downloads with `pattern: release-files*` and `merge-multiple: true`, and checks that one file per expected target is present before attesting. Legs run in parallel, so the build takes as long as the slowest target, not the sum.

## Deployment

Do not trigger deployment on `release: published`: with `GITHUB_TOKEN` it never fires, and with a token it fires when Release Please creates the release, before files are built and attached. Add a final job that needs the publish jobs and dispatches the deploy workflow with the verified tag: `permissions: actions: write`, `env: GH_TOKEN: ${{ github.token }}`, and `gh workflow run deploy.yml --repo "$GITHUB_REPOSITORY" -f tag="$TAG"` (no checkout, so name the repository). The deploy workflow checks the tag's release and attestation before using its files. Use GitHub environments; add required reviewers only where the project explicitly requires them (typically production).

## Artifact Attestation

`actions/attest-build-provenance` signs a provenance record for each file, naming the workflow run's ref and SHA; keep those equal to the tag (see Notes). The attesting job needs `id-token: write` and `attestations: write`. Consumers verify with `gh attestation verify <file> --repo <owner>/<repo>`.

## Artifact Retention

Set `retention-days` on uploads: 3-7 days for CI artifacts, 30-90 for release builds. Released files live on the GitHub Release, not in workflow artifacts.

## Recovery

| Failure | Action |
| --- | --- |
| Release PR missing or stale | Push any commit to the default branch, or re-run the release workflow's latest push run |
| Release PR lacks a required check | Re-run the release job; check `REQUIRED_WORKFLOWS`, `actions: write`, and `workflow_dispatch` on those workflows |
| Tag run's publish job rejected by the registry environment ("not allowed to deploy") | Set the environment's policy to `tag:v*` once the tag protection in Notes holds. Then, if the run's build artifact still exists and it is within GitHub's 30-day re-run window, re-run its failed jobs (`gh run rerun <run id> --failed`), which reuses its built and attested files; otherwise dispatch `release.yml --ref vX.Y.Z`, which rebuilds and keeps the attached-file digest check. Without that protection, the release cannot publish until the rulesets exist |
| Tag created, but no tag run started | The release identity was `GITHUB_TOKEN` without the dispatch step, or an Actions policy refused the actor (the run shows `startup_failure`). Fix the cause, then `gh workflow run release.yml --ref vX.Y.Z` |
| `require-ci` failed: CI failed on the tagged commit for a transient or flaky reason | Re-run CI's failed jobs, then the tag run's failed jobs. Then fix the flaky test. A real defect ships as the next patch release |
| `require-ci` failed: CI never ran on the tagged commit, or was cancelled | `gh workflow run ci.yml --ref vX.Y.Z`, then re-run the tag run's failed jobs. Fix the CI trigger or `concurrency` that lost the run |
| Tagged, build failed for a transient reason (runner, network, registry outage) | `gh workflow run release.yml --ref vX.Y.Z`. Already attached files are kept; a rebuild that produces different bytes stops |
| Tagged, build failed because of the tagged source, lockfile, or build script | Fix on the default branch with a `fix:` commit and ship the next patch release. Dispatching the same tag rebuilds the same defect |
| Registry publish failed | Re-run the failed publish job, which reuses the run's attested files. Registries reject duplicate versions, so a partial publish needs a new patch release |

Version tags are immutable. Never delete or move a published tag.

## Tag Protection

| Ruleset | Rules | Bypass | When |
| --- | --- | --- | --- |
| Release tag immutability | *Restrict updates*, *Restrict deletions* on `v*` | None | Always |
| Release tag creation | *Restrict creations* on `v*` | Only the release identity: the App, or for a PAT a role or team that only the PAT's account holds | Always with tag-triggered publishing. A tag run loads `release.yml` from the tagged commit, so without this rule a writer could tag an unmerged commit whose workflow skips every check. `GITHUB_TOKEN` cannot be granted this bypass, so a `github-token` repository cannot restrict creation and must keep its registry environments closed |
| Release branch writer | *Restrict creations*, *Restrict updates* on `release-please--branches--*` | Only the release identity | With `RELEASE_AUTO_MERGE`: a writer's push to an armed release PR would otherwise merge with it |

Keep them separate so the release identity can create tags without being able to move or delete them.
