# Release Automation Reference

Release Please workflow, ecosystem build and publish steps, attestation, and recovery.

## Model

1. Every push to the default branch runs Release Please. It opens or updates one release PR (`chore: release X.Y.Z`) that bumps version files and writes `CHANGELOG.md` from Conventional Commits.
2. Required checks run on the release PR like any other PR.
3. Merging the release PR creates the `vX.Y.Z` tag and GitHub Release. The same workflow run then builds once from the tag, verifies the installed artifact, attests provenance, attaches files, and publishes.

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
    { "type": "docs", "section": "Documentation" },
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
- Release Please owns `CHANGELOG.md`. Do not hand-edit released entries or keep an `[Unreleased]` section.
- Force a version with a commit footer `Release-As: 1.0.0`.

## Workflow

```yaml
name: Release

on:
  push:
    branches: [main]   # the repository's default branch
  # Recovery only: run from an existing release tag
  # (`gh workflow run release.yml --ref vX.Y.Z`) to rebuild and attach its files.
  # It never creates a tag or a release.
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  # Default-branch runs share one queue. Tag runs (handoff and recovery) get
  # their own group, so a later push cannot replace a pending tag run.
  group: ${{ github.ref_type == 'tag' && format('release-{0}', github.ref_name) || 'release' }}
  cancel-in-progress: false

env:
  # Workflow files whose checks the release PR needs. Each must accept
  # workflow_dispatch unless it only runs on pull_request (see below).
  REQUIRED_WORKFLOWS: ci.yml codeql.yml
  # Identity that opens and merges the release PR: app, pat, or github-token
  # (see "Checks on the Release PR"). With app or pat, a missing credential
  # fails the run instead of silently releasing as GITHUB_TOKEN.
  RELEASE_IDENTITY: app

jobs:
  release-please:
    name: Version and changelog
    if: >-
      github.event_name == 'push' &&
      github.ref_name == github.event.repository.default_branch
    runs-on: ubuntu-latest
    timeout-minutes: 15
    # Holds RELEASE_APP_PRIVATE_KEY or RELEASE_PLEASE_TOKEN; its branch policy
    # releases them only to default-branch runs. No reviewers.
    environment: main
    permissions:
      # actions: write      # only with RELEASE_IDENTITY github-token: approve or dispatch the PR's checks
      contents: write
      pull-requests: write
      issues: write         # release labels
    outputs:
      release_created: ${{ steps.release.outputs.release_created }}
      tag_name: ${{ steps.release.outputs.tag_name }}
    steps:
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
              gh workflow run "$wf" --repo "$repo" --ref "$BRANCH"
            fi
          done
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
          gh pr merge "$NUMBER" --repo "$GITHUB_REPOSITORY" --auto "$method"

  build:
    name: Build and verify
    needs: release-please
    if: >-
      always() &&
      ((needs.release-please.result == 'success' &&
        needs.release-please.outputs.release_created == 'true') ||
       (github.event_name == 'workflow_dispatch' && github.ref_type == 'tag'))
    runs-on: ubuntu-latest
    timeout-minutes: 15
    permissions:
      actions: write        # hand off to a run from the tag
      contents: read
    outputs:
      tag: ${{ steps.tag.outputs.tag }}
      sha: ${{ steps.tag.outputs.sha }}
      version: ${{ steps.tag.outputs.version }}
      deferred: ${{ steps.tag.outputs.deferred }}
    steps:
      - name: Resolve the release tag
        id: tag
        env:
          GH_TOKEN: ${{ github.token }}
          CREATED: ${{ needs.release-please.outputs.tag_name }}
        run: |
          tag="${CREATED:-$GITHUB_REF_NAME}"
          [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$ ]] || { echo "Not a release tag: $tag"; exit 1; }
          sha=$(gh api "repos/$GITHUB_REPOSITORY/commits/refs/tags/$tag" --jq .sha)
          {
            echo "tag=$tag"; echo "sha=$sha"; echo "version=${tag#v}"
          } >> "$GITHUB_OUTPUT"
          # Provenance names this run's commit. If the tag points elsewhere
          # (another push landed first), rerun from the tag instead.
          if [ "$sha" != "$GITHUB_SHA" ]; then
            gh workflow run release.yml --repo "$GITHUB_REPOSITORY" --ref "$tag"
            echo "deferred=true" >> "$GITHUB_OUTPUT"
          fi
      - if: steps.tag.outputs.deferred != 'true'
        uses: actions/checkout@v7
        with:
          ref: ${{ steps.tag.outputs.sha }}
          persist-credentials: false
      # INSERT: ecosystem build into release-files/, a check that the artifact
      # version equals steps.tag.outputs.version, and a smoke test of the
      # installed artifact. Give each step `if: steps.tag.outputs.deferred != 'true'`.
      - if: steps.tag.outputs.deferred != 'true'
        uses: actions/upload-artifact@v7
        with:
          name: release-files
          path: release-files/
          if-no-files-found: error

  github-release:
    name: Attest, attach, and publish the release
    needs: build
    if: always() && needs.build.result == 'success' && needs.build.outputs.deferred != 'true'
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: write
      id-token: write
      attestations: write
    steps:
      - name: The release must exist (drafts are visible only with write access)
        env:
          GH_TOKEN: ${{ github.token }}
          TAG: ${{ needs.build.outputs.tag }}
        run: gh release view "$TAG" --repo "$GITHUB_REPOSITORY" > /dev/null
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
          assets=$(gh release view "$TAG" --repo "$GITHUB_REPOSITORY" --json assets --jq '.assets')
          for f in release-files/*; do
            name=$(basename "$f")
            have=$(jq -r --arg n "$name" '.[] | select(.name == $n) | .digest // empty' <<< "$assets")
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
          if [ "$(gh release view "$TAG" --repo "$GITHUB_REPOSITORY" --json isDraft --jq .isDraft)" = true ]; then
            gh release edit "$TAG" --repo "$GITHUB_REPOSITORY" --prerelease="$pre" --draft=false
          fi

  # INSERT: one publish job per registry, each with
  # `needs: [build, github-release]`,
  # `if: always() && needs.github-release.result == 'success'`,
  # and its own permissions. Registry versions are immutable, so nothing
  # publishes until attestation and attachment succeed.
```

### Notes

- On a release merge, the run is a default-branch push and `github.sha` is normally the tagged merge commit. When another push landed first, `build` hands off to a run from the tag rather than attest the wrong commit. On recovery, dispatch from the tag (`--ref vX.Y.Z`), so the workflow ref and SHA are the tag's and provenance names the tagged commit. Never dispatch recovery from a branch with the tag as an input.
- `always()` lets `build` run on a recovery dispatch, where `release-please` is skipped. Each downstream job still checks its `needs` results.
- Build once, from the tag commit, and publish those exact files. Never rebuild per registry. A rebuild never replaces an attached asset: identical files are skipped and a different digest stops the run.
- Verify the distributable, not the source tree: install the built artifact in a clean environment and run one essential command.
- Gate a registry job on a repository variable (for example `vars.PYPI_PUBLISH == 'true'`) when publishing must start later than tagging. It pauses publishing without editing the workflow.
- Registry environments (`pypi`, `crates-io`, `npm`) run in both default-branch runs and tag runs (the hand-off and recovery), so their deployment policy allows the default branch and the release tag pattern: custom policies `branch:<default branch>` and `tag:v*`. Add `tag:v*` only when both tag rulesets in the table below are active (creating `v*` tags is restricted to the release App, and existing `v*` tags cannot be updated or deleted) and every existing `v*` tag points at a merged release commit on the default branch, with no pending or re-runnable tag run from any other commit (a re-run keeps its original commit); the rules do not vouch for tags or runs made before them. Otherwise any writer could tag, or move a tag to, an unreviewed commit and publish it. Until both exist, keep the environment branch-only and accept that tag hand-off and recovery runs cannot publish; a required reviewer does not help, because the branch policy rejects a tag run before any approval. An environment limited to the default branch fails the publish job in every tag run, leaving a tagged release with nothing published. Never work around it by building from the branch on the tag's commit: provenance then names the run's commit, not the tag. The `main` environment stays default-branch only; tag runs never read it.

## Checks on the Release PR

Events created with `GITHUB_TOKEN` start no workflows, so a release PR opened with it gets no required checks, and a merge made with it does not start the release run. `RELEASE_IDENTITY` declares the identity the repository relies on; Release Please uses the first credential configured:

| Identity | Setup | Result |
| --- | --- | --- |
| GitHub App token (default for the user's own repositories) | Repository variable `RELEASE_APP_CLIENT_ID` and secret `RELEASE_APP_PRIVATE_KEY` in environment `main`, for the user's App installed on this repository (Contents, Pull requests, Issues: read/write). One App serves only repositories with the same trusted maintainers: its key can mint tokens for every repository in the installation | Normal PR events: every check starts at once, including PR-title and code-scanning gates. Can arm auto-merge. The only identity that can bypass a tag creation rule |
| Fine-grained PAT (default for other owners) | `RELEASE_PLEASE_TOKEN` secret in environment `main`, scoped to this repository | Normal PR events and auto-merge; expires, so record the expiry |
| `GITHUB_TOKEN` (only with `RELEASE_IDENTITY: github-token`) | Nothing; uncomment `actions: write` | The step above approves held runs, which keep their PR payload and report every check, or else dispatches each required workflow on the PR branch. Dispatched runs cannot produce checks that need the PR payload (PR title, mutation-floor guard) or satisfy code-scanning protection. Slower, needs `actions: write` and `workflow_dispatch` on those workflows, no auto-merge |

- Keep the key or PAT in an environment named `main` whose deployment branches are limited to the default branch, never as a repository secret: repository secrets reach workflows pushed to any branch. Every job that uses them declares `environment: main`; publish jobs keep their registry environment, since a job has one. The client ID stays a repository variable, so a job missing the environment fails at the token step instead of silently falling back. Each run records a deployment to `main`, which is expected. Recovery runs dispatched from a tag skip this job, so the branch policy does not block them.
- **Fail fast.** The App token is minted only for `app`, and the "Require the release identity" step fails the run unless exactly the declared credential is available: a missing App token or PAT (variable unset, secret absent, job outside the environment), or a leftover PAT under `github-token`. The token chains then always resolve to the declared identity, and a broken setup shows as a red Release run instead of a release PR that never gets its checks. Auto-merge is never armed under `github-token`. Drop the fallback step and `actions: write` from such repositories. Choose `github-token` only for a repository that deliberately runs without a release credential.
- Installing the App and storing its key are credential changes for the user. Set up the workflow first and report the missing App. Until it exists, either let the Release run fail (nothing releases) or set `github-token` temporarily, which keeps releases moving when the held runs can be approved, or when every required check accepts `workflow_dispatch`. Otherwise a check that needs the PR payload or code-scanning protection blocks the release PR until the App or a PAT exists. Switch back to `app` or `pat` once the credential is stored.
- List every required workflow in `REQUIRED_WORKFLOWS`. The approve endpoint is meant for fork PRs and may be refused for a same-repository PR; the step then dispatches.
- After the run, confirm on the release PR that every required check reported. Missing checks block the merge; report them rather than bypassing.
- With `github-token`, the repository must also allow Actions to create pull requests (*Settings → Actions → General → Workflow permissions*). That setting belongs to repository setup; verify it and report it when missing.

## Release Latency

- **Identity.** The App token removes the fallback's polling and dispatched duplicate runs.
- **Auto-merge.** With `vars.RELEASE_AUTO_MERGE == 'true'` and an App or PAT, the release job arms auto-merge on its PR, so every releasable change ships once checks pass instead of when someone notices the release PR. Pushes that land before the checks finish still batch into the same release. The repository must allow auto-merge. Leave the variable unset where a person decides when to release.
- **Merging identity.** Prefer `RELEASE_AUTO_MERGE` with the App token, so the App merges release PRs. A merge made as the user subscribes them to the PR, and Release Please's "Created releases" comment then emails them. That includes auto-merge armed with a fine-grained PAT, which acts as the user, and an agent merging with the user's credentials.
- **Parallel native builds.** Go and Python build every target from one Linux runner; keep those in `build`. When targets need native runners (Windows or macOS installers, Rust targets without cross-compilation), keep tag resolution in `build` and add a matrix job that needs it, checks out `needs.build.outputs.sha`, and uploads `release-files-<target>` whose file names carry the target (`tool-linux-amd64`, not `tool`), since `merge-multiple` silently overwrites same-named files. `github-release` then needs both, adds `needs.<matrix job>.result == 'success'` to its `if` (so one failed target never publishes a partial release), downloads with `pattern: release-files*` and `merge-multiple: true`, and checks that one file per expected target is present before attesting. Legs run in parallel, so the build takes as long as the slowest target, not the sum.

## Ecosystem Build and Publish Steps

These replace the `INSERT` placeholders. Each build stages only the release deliverables in `release-files/`. Release Please already bumps the version file for its release types, so these steps check the version rather than set it.

### Python (uv, PyPI via OIDC)

```yaml
      - uses: astral-sh/setup-uv@v10.4.0
      - run: uv build --out-dir release-files
      - run: uvx twine check --strict release-files/*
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
      - uses: pypa/gh-action-pypi-publish@release/v1
```

### Node.js (npm)

```yaml
      - uses: actions/setup-node@v7
        with:
          node-version: 22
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
          java-version: 21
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
      - uses: dtolnay/rust-toolchain@stable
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
          dotnet-version: 9.x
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

Dependabot PRs merge on their own once required checks pass, except semver-major updates of packages, which wait for a person:

```yaml
# .github/workflows/dependabot-auto-merge.yml
name: Dependabot auto-merge

# pull_request_target runs the default branch's copy of this workflow, so a
# Dependabot PR that changes it or bumps fetch-metadata cannot run its own
# version with a write token. Never check out the PR here.
on: pull_request_target # zizmor: ignore[dangerous-triggers] -- no checkout, no PR input in shell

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
    steps:
      - id: meta
        uses: dependabot/fetch-metadata@25dd0e34f4fe68f24cc83900b1fe3fe149efef98 # v3.1.0
      - id: check
        name: Decide
        env:
          DEPS: ${{ steps.meta.outputs.updated-dependencies-json }}
        run: |
          commits=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER/commits?per_page=100")
          head=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER" --jq .head.sha)
          if [ "$head" != "$HEAD_SHA" ]; then
            echo "Superseded by $head; the run for that commit decides."
            echo "action=none" >> "$GITHUB_OUTPUT"
            exit 0
          fi
          # fetch-metadata reads only the first commit, so require exactly one
          # verified Dependabot commit, and judge every updated dependency.
          single=$(jq 'length == 1 and .[0].author.login == "dependabot[bot]" and .[0].commit.verification.verified == true' <<< "$commits")
          eligible=$(jq 'length > 0 and all(.[]; .packageEcosystem == "github_actions"
            or .updateType == "version-update:semver-patch"
            or .updateType == "version-update:semver-minor")' <<< "${DEPS:-[]}")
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

- Use `pull_request_target` and check out nothing. It runs the default branch's copy of the workflow and its pinned `fetch-metadata`, so a Dependabot PR that edits the workflow or bumps that action never runs its own version with the write token; under `pull_request` it would. A Dependabot-triggered run gets a read-only token by default; the job's `permissions` raise it to what the merge needs.
- Only PRs that Dependabot opened against the default branch qualify. `fetch-metadata` verifies and reads only the PR's first commit, so the `check` step requires exactly one verified Dependabot commit and judges every entry of `updated-dependencies-json`, not the aggregate `update-type`. A dependency without a semver type (a commit-SHA bump) keeps the PR manual. `--match-head-commit` arms auto-merge only for the commit that was judged.
- `package-ecosystem` comes from the branch name, so GitHub Actions reads `github_actions`.
- Runs for the same head commit replace each other. A run whose commit is no longer the live head does nothing, checked again just before it disarms, so an older run or a rerun never undoes the decision for the current head. The last step disarms auto-merge whenever the current head does not qualify, including when the check itself fails.
- Auto-merge is not re-checked at merge time. If someone pushes to an armed Dependabot PR, the run for that push disarms it within seconds, but a required check that finishes first could still merge the push. Avoid pushing to Dependabot PRs; close and recreate them instead.
- GitHub sometimes refuses to arm auto-merge with `GITHUB_TOKEN` for a PR that changes `.github/workflows/`, asking for the `workflow` scope, which that token cannot get. The step then fails and the PR waits for a person. Check the first GitHub Actions update after installing the workflow; if it fails this way, report it rather than adding a user token.
- `--squash` matches this profile's linear history. Use a merge method the repository allows. A required merge queue blocks this workflow: `GITHUB_TOKEN` cannot add PRs to it. Report that instead of installing the workflow.
- Action updates merge at every level, majors included: CI exercises them on the PR. Actions used only by release or deploy jobs are not exercised there; a break shows on the next release run. Where that matters, give those actions their own Dependabot group and exclude it from auto-merge. Package majors stay manual because they can break behavior that CI does not cover. Narrow or widen the rule per repository when the user asks.
- Auto-merge does not wait for checks that are not required. Before adding the workflow, verify the repository allows auto-merge and that a ruleset or branch protection on the default branch requires the aggregate CI check; without a required check, `gh pr merge --auto` merges at once or fails. Repository settings belong to repository setup; report them when missing.
- A merge armed with `GITHUB_TOKEN` starts no workflows, so the default-branch push from a Dependabot merge does not run Release Please, CI, or CodeQL. `ci:` and `build:` commits do not release, and the next push catches up. Do not merge as the release App to avoid that: Dependabot runs cannot read the `main` environment, and a Dependabot secret is readable by every Dependabot run on any branch, which breaks the rule that a shared App key lives only in `main`.

## Recovery

| Failure | Action |
| --- | --- |
| Release PR missing or stale | Push any commit to the default branch, or re-run the release workflow's latest push run |
| Release PR lacks a required check | Re-run the release job; check `REQUIRED_WORKFLOWS`, `actions: write`, and `workflow_dispatch` on those workflows |
| Tag run's publish job rejected by the registry environment ("not allowed to deploy") | If tag rulesets restrict creating `v*` tags to the release App and block updating or deleting them, and existing `v*` tags point at merged release commits (see Notes), add the `tag:v*` deployment policy to that environment and say that it depends on that protection. Then, if the rejected run's commit is the tag's current commit, its build artifact still exists, and it is within GitHub's 30-day re-run window, re-run its failed jobs (`gh run rerun <run id> --failed`), which reuses its built and attested files; otherwise dispatch `release.yml --ref vX.Y.Z`, which rebuilds and keeps the attached-file digest check. Without that protection, keep the environment branch-only: the release cannot publish from its tag until the rulesets exist, and no re-run or dispatch changes that |
| Tagged, build failed for a transient reason (runner, network, registry outage) | `gh workflow run release.yml --ref vX.Y.Z`. Already attached files are kept; a rebuild that produces different bytes stops |
| Tagged, build failed because of the tagged source, lockfile, or build script | Fix on the default branch with a `fix:` commit and ship the next patch release. Dispatching the same tag rebuilds the same defect |
| Registry publish failed | Re-run the failed publish job, which reuses the run's attested files. Registries reject duplicate versions, so a partial publish needs a new patch release |

Version tags are immutable. Never delete or move a published tag.

## Tag Protection

| Ruleset | Rules | Bypass | When |
| --- | --- | --- | --- |
| Release tag immutability | *Restrict updates*, *Restrict deletions* on `v*` | None | Always |
| Release tag creation | *Restrict creations* on `v*` | Only the release App | Only with an App token passed to Release Please. `GITHUB_TOKEN` cannot be granted this bypass, so the rule would block every release |

Keep them separate so the release identity can create tags without being able to move or delete them.
