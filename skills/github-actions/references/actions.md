# Trusted actions

This table is the single source for pins: every example in this skill uses the same ref. Pins were current when written; check each with `gh api repos/<owner>/<repo>/releases/latest --jq .tag_name` before use.

Pin every action to the full commit SHA of a release and keep the version as a comment (`uses: owner/action@<40-hex SHA> # v3.4.0`), in every job; the repository setting that requires SHA pinning fails any other ref at job setup, unless a workflow lockfile covers it. Examples in this skill show tags, except those using a commit pin from the table below; resolve every ref before use: `git ls-remote https://github.com/<owner>/<repo> refs/tags/<tag> "refs/tags/<tag>^{}"` (take the `^{}` commit when the tag is annotated). Pin the exact release that commit belongs to, not a floating major tag, so the comment names a real version and Dependabot can update both. The table lists each action's current major; pin the newest release in that series. Never pin a branch head: `dtolnay/rust-toolchain` keeps its `stable` branch commits outside `master`, and its publisher warns they are eventually garbage-collected, so pin the `master` commit its `v1` tag points to (`# v1`) and select the toolchain with `with: toolchain: stable`. `pypa/gh-action-pypi-publish` releases tags under its `release/v1` branch; pin the newest `v1.x.y` tag. Some publishers stop moving major tags (`astral-sh/setup-uv` has none after `v7`); confirm the tag exists with `git ls-remote --tags https://github.com/<owner>/<repo> <tag>`.

## Selection Criteria

Use an action only when all of these hold:

- Published by GitHub (`actions/*`), a verified creator, or a recognized open-source organization.
- Updated within the past 12 months, open source, and widely used (at least 100 stars).
- Asks for no more permissions than its job needs, and does nothing an official `actions/*` action already does.

## Curated List

| Purpose          | Action                                          |
| ---------------- | ----------------------------------------------- |
| Checkout         | `actions/checkout@v7`                           |
| Artifacts        | `actions/upload-artifact@v7`                    |
| Artifacts        | `actions/download-artifact@v8`                  |
| Attestation      | `actions/attest@v4`                             |
| Cache            | `actions/cache@v6`                              |
| Java             | `actions/setup-java@v6`                         |
| Node.js          | `actions/setup-node@v7`                         |
| Python           | `actions/setup-python@v7`                       |
| Go               | `actions/setup-go@v7`                           |
| .NET             | `actions/setup-dotnet@v6`                       |
| Gradle           | `gradle/actions/setup-gradle@v6`                |
| UV (Python)      | `astral-sh/setup-uv@v10.4.2` (exact; no major tag) |
| Rust toolchain   | `dtolnay/rust-toolchain@v1` (`toolchain: stable`) |
| Rust cache       | `Swatinem/rust-cache@v2`                        |
| Path filter      | `dorny/paths-filter@v4`                         |
| Retry            | `nick-fields/retry@v4`                          |
| Go lint          | `golangci/golangci-lint-action@v10.0.0` (exact; no major tag) |
| GitHub Release   | `softprops/action-gh-release@v3`                |
| Docker buildx    | `docker/setup-buildx-action@v4`                 |
| Docker build     | `docker/build-push-action@v7`                   |
| Docker login     | `docker/login-action@v4`                        |
| PyPI publish     | `pypa/gh-action-pypi-publish@v1.14.3` (exact; no major tag) |
| Test reporter    | `dorny/test-reporter@v3`                        |
| JUnit reporter   | `mikepenz/action-junit-report@v6`               |
| PR title lint    | `amannn/action-semantic-pull-request@v6`        |
| Release PR       | `googleapis/release-please-action@v5`           |
| GitHub App token | `actions/create-github-app-token@v3`            |
| Dependabot PR metadata | `dependabot/fetch-metadata@v3`           |
| Provenance       | `actions/attest-build-provenance@v4`            |
| CodeQL           | `github/codeql-action/init@v4`, `/analyze@v4`   |
| Dependency review | `actions/dependency-review-action@v5.0.1` (exact; no major tag) |
| Workflow scan    | `zizmorcore/zizmor-action@v0.9.2` (exact; no major tag) |
| Container scan   | `anchore/scan-action@v7`                        |
| Markdown lint    | `DavidAnson/markdownlint-cli2-action@v25`       |

### Commit pins in examples

Examples that show a full SHA use these. The weekly pin check compares each release with the newest one.

| Action | Release | Commit |
| ------ | ------- | ------ |
| `dependabot/fetch-metadata` | `v3.1.0` | `25dd0e34f4fe68f24cc83900b1fe3fe149efef98` |

The table above reflects current latest major versions. Action versions
move; see [Action Version Currency](security.md#action-version-currency) for how to
keep them fresh on each repository.
