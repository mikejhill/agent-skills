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
    branches: [main]
  # Recovery only: rebuild and attach the files of an existing release.
  # It never creates a tag or a release.
  workflow_dispatch:
    inputs:
      tag:
        description: Existing release tag to rebuild, such as v0.1.0
        required: true
        type: string

permissions:
  contents: read

concurrency:
  group: release
  cancel-in-progress: false

jobs:
  release-please:
    name: Version and changelog
    if: github.event_name == 'push'
    runs-on: ubuntu-latest
    timeout-minutes: 10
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
      # See "Checks on the release PR".
      - name: Run required checks on the release PR
        if: steps.release.outputs.release_created != 'true'
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          pr=$(gh pr list --repo "$GITHUB_REPOSITORY" --state open \
            --label "autorelease: pending" --json number,headRefName --jq '.[0] // empty')
          [ -z "$pr" ] && { echo "No open release PR"; exit 0; }
          number=$(jq -r .number <<< "$pr"); branch=$(jq -r .headRefName <<< "$pr")
          # A push with nothing releasable leaves the PR on an older base.
          behind=$(gh api "repos/$GITHUB_REPOSITORY/compare/$branch...$GITHUB_SHA" --jq .ahead_by)
          if [ "$behind" != "0" ]; then
            gh api -X PUT "repos/$GITHUB_REPOSITORY/pulls/$number/update-branch" --silent
            sleep 10
          fi
          sha=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$number" --jq .head.sha)
          for attempt in $(seq 1 18); do
            ids=$(gh run list --repo "$GITHUB_REPOSITORY" --commit "$sha" \
              --event pull_request --status action_required --json databaseId --jq '.[].databaseId')
            if [ -n "$ids" ]; then
              for id in $ids; do gh api -X POST "repos/$GITHUB_REPOSITORY/actions/runs/$id/approve"; done
              exit 0
            fi
            sleep 10
          done
          gh workflow run ci.yml --repo "$GITHUB_REPOSITORY" --ref "$branch"
          gh workflow run codeql.yml --repo "$GITHUB_REPOSITORY" --ref "$branch"

  build:
    name: Build and verify
    needs: release-please
    if: >-
      always() &&
      (needs.release-please.outputs.release_created == 'true' ||
       (github.event_name == 'workflow_dispatch' && inputs.tag != ''))
    runs-on: ubuntu-latest
    timeout-minutes: 15
    outputs:
      tag: ${{ steps.tag.outputs.tag }}
      version: ${{ steps.tag.outputs.version }}
    steps:
      - name: Choose the tag
        id: tag
        env:
          CREATED: ${{ needs.release-please.outputs.tag_name }}
          REQUESTED: ${{ inputs.tag }}
        run: |
          tag="${CREATED:-$REQUESTED}"
          [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?$ ]] || { echo "Not a release tag: $tag"; exit 1; }
          echo "tag=$tag" >> "$GITHUB_OUTPUT"
          echo "version=${tag#v}" >> "$GITHUB_OUTPUT"
      - uses: actions/checkout@v6
        with:
          ref: ${{ steps.tag.outputs.tag }}
          persist-credentials: false
      # INSERT: ecosystem build, a check that the artifact version equals
      # steps.tag.outputs.version, and a smoke test of the installed artifact.
      - uses: actions/upload-artifact@v4
        with:
          name: dist
          path: dist/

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
          name: dist
          path: dist/
      - uses: actions/attest-build-provenance@v3
        with:
          subject-path: dist/*
      - env:
          GH_TOKEN: ${{ github.token }}
          TAG: ${{ needs.build.outputs.tag }}
        run: gh release upload "$TAG" dist/* --repo "$GITHUB_REPOSITORY" --clobber

  # INSERT: one publish job per registry, each `needs: build` with
  # `if: always() && needs.build.result == 'success'` and its own permissions.
```

### Notes

- `always()` lets `build` run on a recovery dispatch, where `release-please` is skipped. Each downstream job still checks `needs.build.result`.
- Build once, from the tag, and publish those exact files. Never rebuild per registry.
- Verify the distributable, not the source tree: install the built artifact in a clean environment and run one essential command.
- Gate a registry job on a repository variable (for example `vars.PYPI_PUBLISH == 'true'`) when publishing must start later than tagging. It pauses publishing without editing the workflow.

## Checks on the Release PR

Events created with `GITHUB_TOKEN` start no workflows, so a release PR opened with it gets no required checks and cannot merge. Pick one:

| Option | Setup | Trade-off |
| --- | --- | --- |
| Approve or dispatch (default) | The step above: approve held `pull_request` runs on the release PR's head, else `workflow_dispatch` CI and CodeQL on its branch. Needs `actions: write` and `workflow_dispatch` on those workflows | No secret. Dispatched runs report on the head commit, which satisfies required checks |
| GitHub App token | `actions/create-github-app-token` minting a per-run token for an App installed on this repository only (Contents, Pull requests: read/write) | Normal PR events; one App to create and maintain |
| Fine-grained PAT | `RELEASE_PLEASE_TOKEN` secret scoped to this repository | Expires; record the expiry |

The `token` input above falls back to `GITHUB_TOKEN` when no secret exists, so the same workflow works for all three. A dispatched CodeQL run does not satisfy code-scanning merge protection, which evaluates PR analyses; when that gate is required, approve the held runs or use an App token.

The repository must also allow Actions to create pull requests (*Settings → Actions → General → Workflow permissions*). That setting belongs to repository setup; verify it and report it when missing.

## Ecosystem Build and Publish Steps

These replace the `INSERT` placeholders. `VERSION` is `needs.build.outputs.version` or `steps.tag.outputs.version`. Release Please already bumps the version file for its release types, so these steps check the version rather than set it.

### Python (uv, PyPI via OIDC)

```yaml
      - uses: astral-sh/setup-uv@v8
      - run: uv build
      - run: uvx twine check --strict dist/*
      - name: Version matches the tag
        env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: ls dist/*-"$VERSION"-*.whl
      - name: Install the wheel and run it
        run: |
          uv venv .smoke && uv pip install --python .smoke dist/*.whl
          .smoke/bin/example --version
```

```yaml
  publish-pypi:
    needs: build
    if: always() && needs.build.result == 'success'
    runs-on: ubuntu-latest
    timeout-minutes: 10
    environment: pypi
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@v5
        with:
          name: dist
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
      - run: npm pack --pack-destination dist
```

Publish in its own job with `id-token: write` (required for `--provenance`): `npm publish dist/*.tgz --provenance --access public`, using trusted publishing or `NODE_AUTH_TOKEN`.

### Gradle (Java/Kotlin)

Use `release-type: simple` or `java` with the version in `gradle.properties` as an `extra-files` entry.

```yaml
      - uses: actions/setup-java@v4
        with:
          java-version: 21
          distribution: temurin
      - uses: gradle/actions/setup-gradle@v4
      - run: ./gradlew build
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
          GOOS=linux   GOARCH=amd64 go build -ldflags "-X main.version=$VERSION" -o dist/app-linux-amd64 .
          GOOS=darwin  GOARCH=arm64 go build -ldflags "-X main.version=$VERSION" -o dist/app-darwin-arm64 .
          GOOS=windows GOARCH=amd64 go build -ldflags "-X main.version=$VERSION" -o dist/app-windows-amd64.exe .
```

Go modules publish through the tag; no registry step.

### Rust (crates.io)

```yaml
      - uses: dtolnay/rust-toolchain@stable
      - uses: Swatinem/rust-cache@v2
      - run: cargo build --release
      - run: cargo package
```

Publish with `cargo publish` in its own job, using crates.io trusted publishing where available, else `CARGO_REGISTRY_TOKEN`.

### .NET (NuGet)

```yaml
      - uses: actions/setup-dotnet@v4
        with:
          dotnet-version: 9.x
      - env:
          VERSION: ${{ steps.tag.outputs.version }}
        run: dotnet pack -c Release -p:PackageVersion=$VERSION -o dist/
```

Publish with `dotnet nuget push dist/*.nupkg --source https://api.nuget.org/v3/index.json`, preferring NuGet trusted publishing over an API key.

### Docker

Build and push in its own job on the release tag with `docker/build-push-action`, tagging `v$VERSION` and `latest`. Use `cache-from`/`cache-to: type=gha`, and log in to GHCR with `GITHUB_TOKEN` and `packages: write`.

## Deployment

Deploy is a separate workflow triggered by `release: published` or `workflow_dispatch`. Use GitHub environments; add required reviewers only where the project explicitly requires them (typically production).

## Artifact Attestation

`actions/attest-build-provenance` signs a provenance record for each file. The attesting job needs `id-token: write` and `attestations: write`. Consumers verify with `gh attestation verify <file> --repo <owner>/<repo>`.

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
| Release PR has no checks | Re-run the release job; check `actions: write` and `workflow_dispatch` on CI |
| Tagged, but build or attach failed | Fix on the default branch, then `gh workflow run release.yml -f tag=vX.Y.Z` |
| Registry publish failed | Re-run the failed publish job, or dispatch recovery for the tag. Registries reject duplicate versions, so a partial publish needs a new patch release |

Version tags are immutable. Never delete or move a published tag.

## Tag Protection

Create a tag ruleset for `v*` with *Restrict updates* and *Restrict deletions*. Release Please creates tags through the API with the workflow token; if *Restrict creations* is also set, add the token's actor (GitHub Actions or the App) to the bypass list.
