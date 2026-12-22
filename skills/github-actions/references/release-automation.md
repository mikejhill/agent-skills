# Release Automation Reference

Release Please workflow, ecosystem build and publish steps, attestation, and recovery.

## Model

1. Every push to the default branch runs Release Please. It opens or updates one release PR (`chore: release X.Y.Z`) that bumps version files and writes `CHANGELOG.md` from Conventional Commits.
2. Required checks run on the release PR like any other PR.
3. Merging the release PR makes the default-branch run create the `vX.Y.Z` tag and a draft GitHub Release with the release identity.
4. The tag push starts a run on the tag. Its ref and commit are the tag's, so it builds once from exactly the tagged commit, verifies the installed artifact, attests provenance, attaches files, and publishes. Default-branch runs never build or publish.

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

- Pick `release-type` for the ecosystem (`python`, `node`, `rust`, `maven`, `go`, `simple`). Use `extra-files` for any other file that carries the version, such as a lockfile entry:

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

  build:
    name: Build and verify
    # The tag push, or a recovery dispatch on the tag: github.sha is the tag's commit.
    if: github.ref_type == 'tag'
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
- Build once, from the tag commit, and publish those exact files. Never rebuild per registry. A rebuild never replaces an attached asset: identical files are skipped and a different digest stops the run.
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

## Ecosystem Build and Publish Steps

These replace the `INSERT` placeholders. Each build stages only the release deliverables in `release-files/`. Release Please already bumps the version file for its release types, so these steps check the version rather than set it.

### Python (uv, PyPI via OIDC)

```yaml
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv build --out-dir release-files
      - run: uvx twine check --strict release-files/*
      - name: Sdist is a POSIX pax archive
        # PyPI is moving to reject GNU-format sdists; fail before publishing one.
        run: |
          python3 - release-files/*.tar.gz <<'PY'
          import gzip, pathlib, sys
          POSIX_KEYS = {"atime", "charset", "comment", "ctime", "gid", "gname", "hdrcharset",
                        "linkpath", "mtime", "path", "size", "uid", "uname"}
          failed = False
          for sdist in sys.argv[1:]:
              data, offset = gzip.decompress(pathlib.Path(sdist).read_bytes()), 0
              while data[offset:offset + 512].strip(b"\0"):
                  header = data[offset:offset + 512]
                  size = int(header[124:136].strip(b"\0 ") or b"0", 8)
                  keys, payload, pos = set(), data[offset + 512:offset + 512 + size], 0
                  while header[156:157] in (b"x", b"g") and pos < size:
                      # Records are "<length> <key>=<value>\n"; values may hold newlines.
                      length = int(payload[pos:payload.index(b" ", pos)])
                      if length < 1:
                          keys.add("malformed record")
                          break
                      keys.add(payload[pos:pos + length].split(b" ", 1)[1].split(b"=", 1)[0].decode())
                      pos += length
                  posix_type = header[156:157] in b"\x0001234567xg"
                  if header[257:265] != b"ustar\x0000" or not posix_type or keys - POSIX_KEYS:
                      print(f"{sdist}: not a POSIX pax archive, which PyPI requires")
                      failed = True
                      break
                  offset += 512 + -(-size // 512) * 512
          sys.exit(failed)
          PY
      - name: Version matches the tag
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          # PEP 440 normalizes v1.2.3-rc.1 to 1.2.3rc1; compare parsed versions.
          uv run --no-project --with packaging python - <<'PY'
          import os, pathlib
          from packaging.utils import parse_wheel_filename
          from packaging.version import Version
          wheel = next(pathlib.Path("release-files").glob("*.whl"))
          built = parse_wheel_filename(wheel.name)[1]
          assert built == Version(os.environ["VERSION"]), f"{wheel.name} != {os.environ['VERSION']}"
          PY
      - name: Install the wheel and run it
        run: |
          uv venv .smoke && uv pip install --python .smoke release-files/*.whl
          .smoke/bin/example --version
```

```yaml
  publish-pypi:
    needs: [build, github-release]
    if: always() && needs.github-release.result == 'success'
    runs-on: ubuntu-latest
    timeout-minutes: 10
    environment: pypi
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@v8
        with:
          name: release-files
          path: dist/
      - uses: pypa/gh-action-pypi-publish@v1.14.3
```

### Node.js (npm)

```yaml
      - uses: actions/setup-node@v7
        with:
          node-version: 24
          cache: npm
          registry-url: https://registry.npmjs.org
      - run: npm ci
      - run: npm run build
      - run: mkdir -p release-files && npm pack --pack-destination release-files
      - name: Version matches and the package runs
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          dir=$(mktemp -d) && npm install --prefix "$dir" release-files/*.tgz
          # Check the installed manifest, which is what the tarball ships.
          test "$(node -p "require('$dir/node_modules/example/package.json').version")" = "$VERSION"
          test "$("$dir/node_modules/.bin/example" --version)" = "$VERSION"
```

Publish in its own job with `id-token: write` (required for `--provenance`): `npm publish release-files/*.tgz --provenance --access public`, using trusted publishing or `NODE_AUTH_TOKEN`.

### Gradle (Java/Kotlin)

Use `release-type: simple` or `java` with the version in `gradle.properties` as an `extra-files` entry.

```yaml
      - uses: actions/setup-java@v6
        with:
          java-version: 25
          distribution: temurin
      - uses: gradle/actions/setup-gradle@v6
      - run: ./gradlew build
      - run: mkdir -p release-files && cp build/libs/*.jar release-files/
      - name: Version matches and the jar runs
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          ls release-files/*-"$VERSION".jar
          java -jar release-files/*-"$VERSION".jar --version   # application jars
```

### Go

```yaml
      - uses: actions/setup-go@v7
        with:
          go-version-file: go.mod
      - name: Build binaries
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          GOOS=linux   GOARCH=amd64 go build -ldflags "-X main.version=$VERSION" -o release-files/app-linux-amd64 .
          GOOS=darwin  GOARCH=arm64 go build -ldflags "-X main.version=$VERSION" -o release-files/app-darwin-arm64 .
          GOOS=windows GOARCH=amd64 go build -ldflags "-X main.version=$VERSION" -o release-files/app-windows-amd64.exe .
```

Run the binary for the runner's platform with `--version` and compare it with `VERSION`. Go modules publish through the tag; no registry step.

### Rust (crates.io)

```yaml
      - uses: dtolnay/rust-toolchain@v1
        with:
          toolchain: stable
      - uses: Swatinem/rust-cache@v2
      - run: cargo build --release
      - run: cargo package
      - run: mkdir -p release-files && cp target/package/*.crate release-files/
      - env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: |
          ls release-files/*-"$VERSION".crate
          # Build the staged crate outside the source tree (binary crates).
          dir=$(mktemp -d) && tar -xzf release-files/*.crate -C "$dir"
          cargo install --locked --path "$dir"/* --root "$dir/out"
          "$dir/out/bin/example" --version
```

### .NET (NuGet)

```yaml
      - uses: actions/setup-dotnet@v6
        with:
          dotnet-version: 10.x
      - env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: dotnet pack -c Release -p:PackageVersion=$VERSION -o release-files/
```

Check the `.nupkg` name carries `VERSION`, install it as a local tool or into a scratch project, and run it. Publish with `dotnet nuget push release-files/*.nupkg --source https://api.nuget.org/v3/index.json`, preferring NuGet trusted publishing over an API key.

### Registries That Package From Source

`cargo publish` and Gradle's `publish` or `publishPlugin` build their own upload from source, so the attested file and the uploaded bytes can differ. Prefer uploading the staged files directly where the registry allows it (Maven Central's portal bundle upload, a marketplace upload API). Otherwise run the publish command from the tag commit with locked dependencies, then download the published artifact and compare its digest with the attested file; report a mismatch as a release defect. State in the project's release doc which guarantee applies. Pass signing and registry secrets through `env:` in that job only, and prefer trusted publishing (crates.io, Maven Central portal tokens scoped to the namespace).

### Docker

Build and push `v$VERSION` in its own job on the tag commit with `docker/build-push-action`, gated like a registry job. Promote `latest` in a separate job with `concurrency: docker-latest` (shared across tags, `cancel-in-progress: false`): immediately before promoting, recheck that the tag is GitHub's latest stable release (`gh release view --json tagName,isPrerelease` without a tag argument), then retag the pushed digest (`docker buildx imagetools create -t <image>:latest <image>@<digest>`). A recovery or prerelease then never moves `latest` backward. Use `cache-from`/`cache-to: type=gha`, and log in to GHCR with `GITHUB_TOKEN` and `packages: write`.

## Deployment

Do not trigger deployment on `release: published`: with `GITHUB_TOKEN` it never fires, and with a token it fires when Release Please creates the release, before files are built and attached. Add a final job that needs the publish jobs and dispatches the deploy workflow with the verified tag: `permissions: actions: write`, `env: GH_TOKEN: ${{ github.token }}`, and `gh workflow run deploy.yml --repo "$GITHUB_REPOSITORY" -f tag="$TAG"` (no checkout, so name the repository). The deploy workflow checks the tag's release and attestation before using its files. Use GitHub environments; add required reviewers only where the project explicitly requires them (typically production).

## Artifact Attestation

`actions/attest-build-provenance` signs a provenance record for each file, naming the workflow run's ref and SHA; keep those equal to the tag (see Notes). The attesting job needs `id-token: write` and `attestations: write`. Consumers verify with `gh attestation verify <file> --repo <owner>/<repo>`.

## Artifact Retention

Set `retention-days` on uploads: 3-7 days for CI artifacts, 30-90 for release builds. Released files live on the GitHub Release, not in workflow artifacts.

## Dependabot

```yaml
# .github/dependabot.yml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
    commit-message:
      prefix: ci
    groups:
      actions:
        patterns: ["*"]
    cooldown:
      default-days: 7
```

Add one entry per package ecosystem with `prefix: build` (runtime) and `prefix-development: chore`, grouped by dependency type. Keep `cooldown` on every entry at 7 days unless the user sets another value. `ci` and `build` commits do not release; a security fix that must ship needs a `fix:` commit.

### Auto-merge

Dependabot PRs merge on their own once required checks pass. Semver-major updates wait for a person unless the repository variable `DEPENDABOT_MERGE_MAJORS` is `true`.

Install this as its own workflow file, exactly as shown. It arms auto-merge as soon as the PR opens, and GitHub then merges when the required checks pass, so do not gate arming on CI, move it into `ci.yml`, or make it a reusable `workflow_call` workflow. In the answer, always tell the user:

- The repository must allow auto-merge, and the default branch must require the aggregate CI check: auto-merge waits only for required checks, so without one it merges at once.
- Keep the 7-day `cooldown` on every Dependabot entry.
- When majors are wanted, set `DEPENDABOT_MERGE_MAJORS` to `true`, and warn that actions used only by release or deploy jobs are not exercised by PR CI, so a breaking major of one shows only on the next release (unless the PR runs a release dry run).

```yaml
# .github/workflows/dependabot-auto-merge.yml
name: Dependabot auto-merge

# pull_request, not pull_request_target: GitHub blocks pull_request_target by
# default in public repositories. The job holds a write token, so it runs no
# third-party action and never checks out the PR: the decision reads only the
# verified Dependabot commit through the API.
on: pull_request

permissions: {}

concurrency:
  group: dependabot-auto-merge-${{ github.event.pull_request.number }}-${{ github.event.pull_request.head.sha }}
  cancel-in-progress: true

jobs:
  auto-merge:
    if: >-
      github.event.pull_request.user.login == 'dependabot[bot]' &&
      github.event.pull_request.base.ref == github.event.repository.default_branch
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      contents: write
      pull-requests: write
    env:
      GH_TOKEN: ${{ github.token }}
      PR_URL: ${{ github.event.pull_request.html_url }}
      PR_NUMBER: ${{ github.event.pull_request.number }}
      HEAD_SHA: ${{ github.event.pull_request.head.sha }}
      # Repository variable: 'true' once CI is strong enough to catch breaking changes.
      MERGE_MAJORS: ${{ vars.DEPENDABOT_MERGE_MAJORS }}
    steps:
      - id: check
        name: Decide
        run: |
          commits=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER/commits?per_page=100")
          head=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER" --jq .head.sha)
          if [ "$head" != "$HEAD_SHA" ]; then
            echo "Superseded by $head; the run for that commit decides."
            echo "action=none" >> "$GITHUB_OUTPUT"
            exit 0
          fi
          # Exactly one verified Dependabot commit, and it is the head.
          single=$(jq --arg sha "$HEAD_SHA" 'length == 1 and .[0].sha == $sha
            and .[0].author.login == "dependabot[bot]"
            and .[0].commit.verification.verified == true' <<< "$commits")
          # Dependabot ends that commit message with the update list as YAML between
          # "---" and "...". Read the last complete block that starts with
          # updated-dependencies; print nothing when there is none, which disarms.
          types=$(jq -r '.[0].commit.message' <<< "$commits" | awk '
            /^---$/ { on = 1; hdr = 0; n = 0; done = 0; next }
            !on { next }
            /^\.\.\.$/ { on = 0; done = hdr && n > 0; next }
            /^updated-dependencies:$/ { hdr = 1; next }
            !hdr { next }
            /^- / { t[++n] = "null" }
            n && /^[- ] *update-type:/ { v = $0; sub(/^[- ] *update-type: */, "", v); if (v != "") t[n] = v }
            END { if (done) for (i = 1; i <= n; i++) print t[i] }')
          # Every dependency must qualify: patch and minor always, majors only where
          # the repository opts in. A dependency without a semver type (a commit-SHA
          # bump) keeps the PR for a person.
          eligible=$(jq -R -s --arg majors "$MERGE_MAJORS" '
            split("\n") | map(select(. != "")) | length > 0 and all(.[];
              . == "version-update:semver-patch" or . == "version-update:semver-minor"
              or (. == "version-update:semver-major" and $majors == "true"))' <<< "$types")
          echo "single=$single eligible=$eligible"
          if [ "$single" = true ] && [ "$eligible" = true ]; then
            echo "action=arm" >> "$GITHUB_OUTPUT"
          else
            echo "action=disarm" >> "$GITHUB_OUTPUT"
          fi
      - name: Arm auto-merge
        if: steps.check.outputs.action == 'arm'
        run: gh pr merge --auto --squash --match-head-commit "$HEAD_SHA" "$PR_URL"
      - name: Leave this update for a person
        if: ${{ !cancelled() && steps.check.outputs.action != 'arm' && steps.check.outputs.action != 'none' }}
        run: |
          # Act only for the live head: an older run must not undo a newer decision.
          state=$(gh pr view "$PR_URL" --json headRefOid,autoMergeRequest)
          if [ "$(jq -r .headRefOid <<< "$state")" != "$HEAD_SHA" ]; then
            echo "Superseded; the run for the current head decides."
          elif [ "$(jq '.autoMergeRequest != null' <<< "$state")" = true ]; then
            gh pr merge --disable-auto "$PR_URL"
          fi
```

- Trigger on `pull_request`. GitHub blocks `pull_request_target` by default in public repositories that have no Actions event policy allowing it (enforced since 2026-12-02); such a run fails at startup on every PR, not only Dependabot's. Do not add an event policy to re-allow it: it is a per-repository security setting GitHub advises against. A Dependabot-triggered `pull_request` run gets a read-only token by default; the job's `permissions` raise it to what the merge needs.
- Under `pull_request` the PR's own copy of the workflow runs, so the job that holds the write token runs no action and checks out nothing: a Dependabot PR that bumps an action cannot run that new code with the token. The decision reads only the PR's commits through the API. Do not use `dependabot/fetch-metadata` here; the `Decide` step parses the same metadata from the commit message.
- Only PRs that Dependabot opened against the default branch qualify. The `Decide` step requires exactly one verified Dependabot commit that is the PR head, and judges every dependency in the `updated-dependencies` list Dependabot writes at the end of that commit message, not an aggregate. A dependency without an `update-type` (a commit-SHA bump) keeps the PR for a person, and so does a missing or incomplete list. `--match-head-commit` arms auto-merge only for the commit that was judged.
- GitHub starts no `pull_request` run while a PR has a merge conflict. Dependabot rebases a conflicted PR itself, which pushes a new head and starts a run. If a PR stays open after its checks pass, comment `@dependabot rebase` on it.
- Runs for the same head commit replace each other. A run whose commit is no longer the live head does nothing, checked again just before it disarms, so an older run or a rerun never undoes the decision for the current head. The last step disarms auto-merge whenever the current head does not qualify, including when the check itself fails.
- Auto-merge is not re-checked at merge time. If someone pushes to an armed Dependabot PR, the run for that push disarms it within seconds, but a required check that finishes first could still merge the push. Avoid pushing to Dependabot PRs; close and recreate them instead.
- GitHub sometimes refuses to arm auto-merge with `GITHUB_TOKEN` for a PR that changes `.github/workflows/`, asking for the `workflow` scope, which that token cannot get. The step then fails and the PR waits for a person. Check the first GitHub Actions update after installing the workflow; if it fails this way, report it rather than adding a user token.
- `--squash` matches this profile's linear history. Use a merge method the repository allows. A required merge queue blocks this workflow: `GITHUB_TOKEN` cannot add PRs to it. Report that instead of installing the workflow.
- Majors, of actions and packages alike, merge only with `DEPENDABOT_MERGE_MAJORS=true`. Set it only after checking that the required checks would catch a breaking change in each ecosystem: tests import and exercise the runtime dependencies, the build or package step runs on PRs, and dev tools are actually invoked. Actions used only by release or deploy jobs are not exercised on a PR, so an opted-in repository needs a PR-time dry run of its release path (build, attest, publish to a test index or with `--dry-run`); without one, a broken release action shows only on the next release. Leave the variable unset where the checks would not catch a break.
- Auto-merge does not wait for checks that are not required. Before adding the workflow, verify the repository allows auto-merge and that a ruleset or branch protection on the default branch requires the aggregate CI check; without a required check, `gh pr merge --auto` merges at once or fails. Repository settings belong to repository setup; report them when missing.
- A merge armed with `GITHUB_TOKEN` starts no workflows, so the default-branch push from a Dependabot merge does not run Release Please, CI, or CodeQL. `ci:` and `build:` commits do not release, and the next push catches up. Do not merge as the release App to avoid that: Dependabot runs cannot read the `main` environment, and a Dependabot secret is readable by every Dependabot run on any branch, which breaks the rule that a shared App key lives only in `main`.

## Recovery

| Failure | Action |
| --- | --- |
| Release PR missing or stale | Push any commit to the default branch, or re-run the release workflow's latest push run |
| Release PR lacks a required check | Re-run the release job; check `REQUIRED_WORKFLOWS`, `actions: write`, and `workflow_dispatch` on those workflows |
| Tag run's publish job rejected by the registry environment ("not allowed to deploy") | Set the environment's policy to `tag:v*` once the tag protection in Notes holds. Then, if the run's build artifact still exists and it is within GitHub's 30-day re-run window, re-run its failed jobs (`gh run rerun <run id> --failed`), which reuses its built and attested files; otherwise dispatch `release.yml --ref vX.Y.Z`, which rebuilds and keeps the attached-file digest check. Without that protection, the release cannot publish until the rulesets exist |
| Tag created, but no tag run started | The release identity was `GITHUB_TOKEN` without the dispatch step, or an Actions policy refused the actor (the run shows `startup_failure`). Fix the cause, then `gh workflow run release.yml --ref vX.Y.Z` |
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
