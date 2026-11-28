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
  group: release
  cancel-in-progress: false

env:
  # Workflow files whose checks the release PR needs. Each must accept
  # workflow_dispatch unless it only runs on pull_request (see below).
  REQUIRED_WORKFLOWS: ci.yml codeql.yml

jobs:
  release-please:
    name: Version and changelog
    if: >-
      github.event_name == 'push' &&
      github.ref_name == github.event.repository.default_branch
    runs-on: ubuntu-latest
    timeout-minutes: 15
    permissions:
      actions: write        # approve and dispatch checks on the release PR
      contents: write
      pull-requests: write
      issues: write         # release labels
    outputs:
      release_created: ${{ steps.release.outputs.release_created }}
      tag_name: ${{ steps.release.outputs.tag_name }}
    steps:
      - id: release
        uses: googleapis/release-please-action@v5
        with:
          token: ${{ secrets.RELEASE_PLEASE_TOKEN || secrets.GITHUB_TOKEN }}
          config-file: release-please-config.json
          manifest-file: .release-please-manifest.json
      # See "Checks on the Release PR".
      - name: Run required checks on the release PR
        if: steps.release.outputs.release_created != 'true'
        env:
          GH_TOKEN: ${{ github.token }}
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
            gh api -X PUT "repos/$repo/pulls/$number/update-branch" --silent
            sleep 15
          fi
          sha=$(gh api "repos/$repo/pulls/$number" --jq .head.sha)
          for wf in $REQUIRED_WORKFLOWS; do
            started=false
            for _ in $(seq 1 12); do
              runs=$(gh run list --repo "$repo" --workflow "$wf" --commit "$sha" \
                --json databaseId,status,headBranch --jq "[.[] | select(.headBranch == \"$branch\")]")
              held=$(jq -r '.[] | select(.status == "action_required") | .databaseId' <<< "$runs")
              for id in $held; do gh api -X POST "repos/$repo/actions/runs/$id/approve"; done
              if [ "$(jq length <<< "$runs")" != "0" ]; then started=true; break; fi
              sleep 10
            done
            if [ "$started" = false ]; then
              gh workflow run "$wf" --repo "$repo" --ref "$branch"
            fi
          done

  build:
    name: Build and verify
    needs: release-please
    if: >-
      always() &&
      (needs.release-please.outputs.release_created == 'true' ||
       (github.event_name == 'workflow_dispatch' && github.ref_type == 'tag'))
    runs-on: ubuntu-latest
    timeout-minutes: 15
    outputs:
      tag: ${{ steps.tag.outputs.tag }}
      sha: ${{ steps.tag.outputs.sha }}
      version: ${{ steps.tag.outputs.version }}
    steps:
      - name: Resolve the release tag
        id: tag
        env:
          GH_TOKEN: ${{ github.token }}
          CREATED: ${{ needs.release-please.outputs.tag_name }}
        run: |
          tag="${CREATED:-$GITHUB_REF_NAME}"
          [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$ ]] || { echo "Not a release tag: $tag"; exit 1; }
          gh release view "$tag" --repo "$GITHUB_REPOSITORY" > /dev/null   # the release must exist
          sha=$(gh api "repos/$GITHUB_REPOSITORY/commits/refs/tags/$tag" --jq .sha)
          echo "tag=$tag" >> "$GITHUB_OUTPUT"
          echo "sha=$sha" >> "$GITHUB_OUTPUT"
          echo "version=${tag#v}" >> "$GITHUB_OUTPUT"
      - uses: actions/checkout@v6
        with:
          ref: ${{ steps.tag.outputs.sha }}
          persist-credentials: false
      # INSERT: ecosystem build into release-files/, a check that the artifact
      # version equals steps.tag.outputs.version, and a smoke test of the
      # installed artifact.
      - uses: actions/upload-artifact@v4
        with:
          name: release-files
          path: release-files/
          if-no-files-found: error

  github-release:
    name: Attest and attach
    needs: build
    if: always() && needs.build.result == 'success'
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: write
      id-token: write
      attestations: write
    steps:
      - uses: actions/download-artifact@v5
        with:
          name: release-files
          path: release-files/
      - uses: actions/attest-build-provenance@v3
        with:
          subject-path: release-files/*
      - env:
          GH_TOKEN: ${{ github.token }}
          TAG: ${{ needs.build.outputs.tag }}
        run: gh release upload "$TAG" release-files/* --repo "$GITHUB_REPOSITORY" --clobber

  # INSERT: one publish job per registry, each with
  # `needs: [build, github-release]`,
  # `if: always() && needs.github-release.result == 'success'`,
  # and its own permissions. Registry versions are immutable, so nothing
  # publishes until attestation and attachment succeed.
```

### Notes

- On a release merge, the run is a default-branch push, so `github.sha` is the merge commit that Release Please tagged and provenance names it. On recovery, dispatch from the tag (`--ref vX.Y.Z`), so the workflow ref and SHA are the tag's and provenance names the tagged commit. Never dispatch recovery from a branch with the tag as an input.
- `always()` lets `build` run on a recovery dispatch, where `release-please` is skipped. Each downstream job still checks its `needs` results.
- Build once, from the tag commit, and publish those exact files. Never rebuild per registry.
- Verify the distributable, not the source tree: install the built artifact in a clean environment and run one essential command.
- Gate a registry job on a repository variable (for example `vars.PYPI_PUBLISH == 'true'`) when publishing must start later than tagging. It pauses publishing without editing the workflow.

## Checks on the Release PR

Events created with `GITHUB_TOKEN` start no workflows, so a release PR opened with it gets no required checks and cannot merge. Pick one:

| Option | Setup | Trade-off |
| --- | --- | --- |
| Approve or dispatch (default) | The step above: for each required workflow, approve its held runs on the release PR's head; if it has no run, `workflow_dispatch` it on the PR branch. Needs `actions: write` and `workflow_dispatch` on those workflows | No secret. Dispatched runs report on the head commit, which satisfies required status checks |
| GitHub App token | `actions/create-github-app-token` minting a per-run token for an App installed on this repository only (Contents, Pull requests: read/write) | Normal PR events, so every check runs; one App to create and maintain |
| Fine-grained PAT | `RELEASE_PLEASE_TOKEN` secret scoped to this repository | Normal PR events; expires, so record the expiry |

- The `token` input falls back to `GITHUB_TOKEN` when no secret exists, so the same workflow serves all three. With a token, normal runs exist and the step dispatches nothing.
- List every required workflow in `REQUIRED_WORKFLOWS`. A check that needs the PR payload (such as a PR-title check) cannot be dispatched; it runs only through the approve path or a token. Its title is fixed by `pull-request-title-pattern`, so it passes once it runs.
- Dispatched CodeQL does not satisfy code-scanning merge protection, which evaluates PR analyses. When that gate is required, rely on the approve path or use a token.
- After the step, confirm on the release PR that every required check reported. Missing checks block the merge; report them rather than bypassing.
- The repository must also allow Actions to create pull requests (*Settings → Actions → General → Workflow permissions*). That setting belongs to repository setup; verify it and report it when missing.

## Ecosystem Build and Publish Steps

These replace the `INSERT` placeholders. Each build stages only the release deliverables in `release-files/`. Release Please already bumps the version file for its release types, so these steps check the version rather than set it.

### Python (uv, PyPI via OIDC)

```yaml
      - uses: astral-sh/setup-uv@v8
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
      - uses: actions/download-artifact@v5
        with:
          name: release-files
          path: dist/
      - uses: pypa/gh-action-pypi-publish@release/v1
```

### Node.js (npm)

```yaml
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
          registry-url: https://registry.npmjs.org
      - run: npm ci
      - run: npm run build
      - run: mkdir -p release-files && npm pack --pack-destination release-files
```

Publish in its own job with `id-token: write` (required for `--provenance`): `npm publish release-files/*.tgz --provenance --access public`, using trusted publishing or `NODE_AUTH_TOKEN`.

### Gradle (Java/Kotlin)

Use `release-type: simple` or `java` with the version in `gradle.properties` as an `extra-files` entry.

```yaml
      - uses: actions/setup-java@v4
        with:
          java-version: 21
          distribution: temurin
      - uses: gradle/actions/setup-gradle@v4
      - run: ./gradlew build
      - run: mkdir -p release-files && cp build/libs/*.jar release-files/
```

Publish with `./gradlew publish` (Maven Central) or `./gradlew publishPlugin` (JetBrains Marketplace), passing signing and registry secrets through `env:` in the publish job only.

### Go

```yaml
      - uses: actions/setup-go@v5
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

Go modules publish through the tag; no registry step.

### Rust (crates.io)

```yaml
      - uses: dtolnay/rust-toolchain@stable
      - uses: Swatinem/rust-cache@v2
      - run: cargo build --release
      - run: cargo package
      - run: mkdir -p release-files && cp target/package/*.crate release-files/
```

Publish with `cargo publish` in its own job, using crates.io trusted publishing where available, else `CARGO_REGISTRY_TOKEN`.

### .NET (NuGet)

```yaml
      - uses: actions/setup-dotnet@v4
        with:
          dotnet-version: 9.x
      - env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: dotnet pack -c Release -p:PackageVersion=$VERSION -o release-files/
```

Publish with `dotnet nuget push release-files/*.nupkg --source https://api.nuget.org/v3/index.json`, preferring NuGet trusted publishing over an API key.

### Docker

Build and push in its own job on the tag commit with `docker/build-push-action`, tagging `v$VERSION` and `latest`, and gate it like a registry job. Use `cache-from`/`cache-to: type=gha`, and log in to GHCR with `GITHUB_TOKEN` and `packages: write`.

## Deployment

Do not trigger deployment on `release: published`: with `GITHUB_TOKEN` it never fires, and with a token it fires when Release Please creates the release, before files are built and attached. Add a final job that needs the publish jobs and dispatches the deploy workflow with the verified tag (`gh workflow run deploy.yml -f tag=$TAG`, with `actions: write`). The deploy workflow checks the tag's release and attestation before using its files. Use GitHub environments; add required reviewers only where the project explicitly requires them (typically production).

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

Add one entry per package ecosystem with `prefix: build` (runtime) and `prefix-development: chore`, grouped by dependency type. `ci` and `build` commits do not release; a security fix that must ship needs a `fix:` commit.

## Recovery

| Failure | Action |
| --- | --- |
| Release PR missing or stale | Push any commit to the default branch, or re-run the release workflow's latest push run |
| Release PR lacks a required check | Re-run the release job; check `REQUIRED_WORKFLOWS`, `actions: write`, and `workflow_dispatch` on those workflows |
| Tagged, build failed for a transient reason (runner, network, registry outage) | `gh workflow run release.yml --ref vX.Y.Z` |
| Tagged, build failed because of the tagged source, lockfile, or build script | Fix on the default branch with a `fix:` commit and ship the next patch release. Dispatching the same tag rebuilds the same defect |
| Registry publish failed | Re-run the failed publish job. Registries reject duplicate versions, so a partial publish needs a new patch release |

Version tags are immutable. Never delete or move a published tag.

## Tag Protection

Use two tag rulesets for `v*`:

| Ruleset | Rules | Bypass |
| --- | --- | --- |
| Release tag creation | *Restrict creations* | Only the release identity (GitHub Actions, or the App) |
| Release tag immutability | *Restrict updates*, *Restrict deletions* | None |

Keeping them separate lets automation create tags without also being able to move or delete them.
