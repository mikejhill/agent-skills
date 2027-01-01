# Verification Workflows

Security analysis and slow quality signals that sit beside CI. The mutation testing workflows are in mutation-testing.md.

| Workflow | File | Trigger | Gate |
| --- | --- | --- | --- |
| CodeQL | `codeql.yml` | `pull_request`, `merge_group`, default-branch `push`, weekly `schedule`, `workflow_dispatch` | Code-scanning merge protection |
| Security scan | `security.yml` | `pull_request`, `merge_group`, default-branch `push`, `workflow_dispatch` | Required check |
| Mutation testing | `mutation.yml`, `mutation-pr.yml` | Weekly `schedule` and `workflow_dispatch`; `pull_request` for the diff run | None. Issues, floor PRs, PR annotations |
| Mutation floor guard | `mutation-floor.yml` | `pull_request` (including label changes), `merge_group` | Required check |
| Dependency audit | Job in `ci.yml` | With CI | `ci-pass` |

## CodeQL

```yaml
name: CodeQL

on:
  pull_request:
  merge_group:
  push:
    branches: [main]
  schedule:
    - cron: "23 6 * * 1"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: codeql-${{ github.event.pull_request.number || github.run_id }}
  # Default-branch runs keep a result per commit; only PR pushes supersede.
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  analyze:
    name: Analyze (${{ matrix.language }})
    runs-on: ubuntu-latest
    timeout-minutes: 30
    permissions:
      actions: read          # workflow metadata, needed in private repositories
      contents: read
      security-events: write
    strategy:
      fail-fast: false
      matrix:
        language: [python, actions]
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: github/codeql-action/init@v4
        with:
          languages: ${{ matrix.language }}
          queries: security-and-quality
      - uses: github/codeql-action/analyze@v4
        with:
          category: /language:${{ matrix.language }}
```

- Include `actions` in every matrix: it scans the workflows themselves.
- Compiled languages need `build-mode` (`none` where supported, else `autobuild` or manual build steps).
- Use an advanced workflow like this one, not default setup, when the release PR pattern dispatches CodeQL (default setup cannot be dispatched), or when Dependabot PRs merge unattended (GitHub does not hold them to the code-scanning gate when default setup analyzed them).
- GitHub rejects this workflow's results while default setup is on, so moving over leaves a gap. Keep it to minutes: get the PR reviewed and its other checks green, turn default setup off, rerun CodeQL, merge, and confirm an analysis of each language on the default branch. If the PR cannot merge, turn default setup back on. Keep the languages, query suite, and `/language:<language>` category that default setup used, so existing alerts carry over.

### Auto-merge that stalls after CodeQL

GitHub can miss a waiting auto-merge when the last required check ends within seconds of the CodeQL analysis: the PR stays open with every check green, auto-merge on, and a mergeable state of `clean`. It happens where CI is about as fast as CodeQL. GitHub does not document it. An extra check that is not required does not reliably prevent it, so make the required aggregate check end at least 30 seconds after the analysis. Where CI is slower than CodeQL, this step waits for nothing:

```yaml
  ci-pass:
    # ...
    timeout-minutes: 35      # longer than CodeQL takes
    permissions:
      checks: read
    steps:
      # ... first the step that verifies every job
      - name: Let code scanning settle
        if: github.event_name == 'pull_request'
        env:
          GH_TOKEN: ${{ github.token }}
          HEAD: ${{ github.event.pull_request.head.sha }}
        run: |
          while [ "$SECONDS" -lt 1500 ]; do
            waits=$(timeout 60 gh api --paginate "repos/$GITHUB_REPOSITORY/commits/$HEAD/check-runs?per_page=100" --jq '
              .check_runs[] | select(.app.slug == "github-actions" and (.name | startswith("Analyze (")))
              | if .status == "completed" then (.completed_at | fromdate) + 30 - now | ceil else 10 end') || waits=10
            wait=$(sort -n <<< "$waits" | tail -n 1)
            # The analysis may not be listed yet; after a minute there is none to wait for.
            if [ -z "$wait" ]; then wait=$((SECONDS < 60 ? 10 : 0)); fi
            [ "$wait" -gt 0 ] || exit 0
            sleep "$wait"
          done
          echo "::warning::CodeQL is still running; a waiting auto-merge may need a push"
```

- Add it wherever the code-scanning rule gates auto-merged PRs. It works with default setup too, whose jobs have the same names; match the names the repository's analysis jobs really have.
- To free a PR that is stuck now, first check that auto-merge is still on and no review thread is open. Then re-run a quick job of the current head that a required check depends on and that is not CodeQL, such as the workflow scan (`gh run rerun --job <job id>`), and confirm that the PR merged. It merges as whoever turned auto-merge on, so a release PR still merges as the release App. Do not bypass a rule or remove the code-scanning rule to get past it.

## Pull Request Security Scan

Dependency review blocks a PR that adds a known vulnerability. zizmor blocks unsafe workflow code, such as template injection or a token with too many permissions. Keep them out of `ci.yml`, in their own `security.yml` with one required check:

```yaml
name: Security

on:
  pull_request:
  merge_group:
  push:
    branches: [main]
  workflow_dispatch:

permissions: {}

concurrency:
  group: security-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  dependencies:
    name: Dependency review
    # Needs a PR or merge group to compare. Drop the private condition, here and in
    # REVIEWED, where the repository has GitHub Code Security.
    if: contains(fromJSON('["pull_request", "merge_group"]'), github.event_name) && !github.event.repository.private
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: read
    steps:
      - uses: actions/dependency-review-action@v5.0.1
        with:
          fail-on-severity: moderate
          fail-on-scopes: runtime, development, unknown

  workflows:
    name: Workflow scan
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: zizmorcore/zizmor-action@v0.9.2
        with:
          advanced-security: false   # fail the job instead of uploading alerts
          annotations: true
          collect: all               # also a committed workflow that .gitignore matches
          strict-collection: true    # a file it cannot parse fails the scan
          min-severity: medium

  security-pass:
    if: always()
    needs: [dependencies, workflows]
    runs-on: ubuntu-latest
    timeout-minutes: 2
    steps:
      - env:
          DEPENDENCIES: ${{ needs.dependencies.result }}
          WORKFLOWS: ${{ needs.workflows.result }}
          REVIEWED: ${{ contains(fromJSON('["pull_request", "merge_group"]'), github.event_name) && !github.event.repository.private }}
        run: |
          [ "$WORKFLOWS" = success ]
          # Dependency review may be skipped only where it cannot run.
          [ "$DEPENDENCIES" = success ] || { [ "$REVIEWED" = false ] && [ "$DEPENDENCIES" = skipped ]; }
```

- Dependency review sees only what the PR changes, so existing alerts never block it. zizmor scans every workflow, so a finding that already exists blocks every PR. In the answer, always tell the user both parts: the scan covers existing workflows, and their findings must be fixed or accepted before the check is required. Accept one only with `# zizmor: ignore[rule]` and the reason on the same line.
- Neither job takes a secret or writes anything, so PRs from forks and from Dependabot run both in full.
- Report new advisories in unchanged dependencies from a schedule or Dependabot alerts, not from this check: they would block unrelated PRs.
- An owner with several repositories moves the jobs into one shared reusable workflow, pinned by SHA like an action. The required check is then named `<caller job> / <called job>`.
- A dispatched run has nothing to compare, so it passes without a dependency review. A release PR whose checks are only dispatched (the `github-token` release identity) is therefore not reviewed; its dependencies were, on the PRs that changed them.
- Exceptions for one advisory go in `allow-ghsas`, with the reason and an expiry date in a comment.

## Container Scan

A repository that publishes an image scans it in the CI job that builds it, before anything is pushed, and `ci-pass` counts that job:

```yaml
      - uses: docker/build-push-action@v7
        with:
          load: true
          tags: app:scan
      - uses: anchore/scan-action@v7
        with:
          image: app:scan
          severity-cutoff: high
          only-fixed: true       # an unfixed base image CVE must not block every PR
          output-format: table
```

Rebuild and scan on a weekly schedule too: base images gain CVEs without a commit.

## Dependency Audit

Audit the project's locked dependencies, not the audit tool's own environment, and apply the gate to structured output rather than the scanner's exit code (most exit nonzero for any finding): `npm audit --omit=dev`, `cargo audit`, `osv-scanner --lockfile=<file>`, or for uv the job below. Bare `uvx pip-audit` scans only its isolated tool environment. Fail on known vulnerabilities with a fix available; a missing or incomplete report is a scanner failure, never a pass. Record accepted exceptions with an expiry next to the config.

Audit every platform the lockfile covers from one runner. Exported requirements keep environment markers (`; sys_platform == 'win32'`, `; python_full_version < '3.14'`), and pip-audit silently drops requirements whose marker does not match the runner, so platform- and version-gated packages go unaudited. Strip the markers first: pip-audit with `--disable-pip` checks each pinned name and version against the advisory database without installing anything, so the runner's platform does not matter.

```yaml
  audit:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@v10.4.2
      - name: Export locked dependencies for every platform
        run: |
          # Add --no-emit-workspace when local workspace members exist (they have no registry hash).
          uv export --frozen --no-emit-project --format requirements-txt -o audit.txt
          # Drop each requirement's environment marker, keeping its hash continuation.
          sed -E -i '/^[A-Za-z0-9]/s/ ;[^\\]*/ /' audit.txt
      - name: Audit
        run: |
          # A fresh path per run, so a stale report can never stand in for this scan.
          report="$RUNNER_TEMP/pip-audit-$GITHUB_RUN_ID.json"; rm -f "$report"
          set +e; uvx pip-audit --disable-pip --require-hashes -r audit.txt -f json -o "$report"; set -e
          REPORT="$report" python3 - <<'PY'
          import json, os, re, sys
          norm = lambda n: re.sub(r"[-_.]+", "-", n).lower()
          want = {(norm(m[1]), m[2]) for m in re.finditer(r"^([A-Za-z0-9][\w.-]*)==([^\s;\\]+)", open("audit.txt").read(), re.M)}
          try:
              deps = json.load(open(os.environ["REPORT"]))["dependencies"]
          except (OSError, ValueError, KeyError) as exc:
              sys.exit(f"::error::No valid pip-audit report: {exc}")
          got = {(norm(d["name"]), d.get("version")) for d in deps if not d.get("skip_reason")}
          skipped = sorted(d["name"] for d in deps if d.get("skip_reason"))
          missing = sorted(f"{n}=={v}" for n, v in want - got)
          fixable = sorted({f"{d['name']} {d['version']}: {v['id']} (fix: {', '.join(v['fix_versions'])})"
                            for d in deps for v in d.get("vulns", []) if v.get("fix_versions")})
          for d in deps:
              for v in d.get("vulns", []):
                  if not v.get("fix_versions"):
                      print(f"::warning::{d['name']} {d['version']}: {v['id']} has no fix yet")
          if missing or skipped:
              sys.exit(f"::error::Audit incomplete. Missing: {missing} Skipped: {skipped}")
          if fixable:
              sys.exit("::error::Fixable vulnerabilities:\n" + "\n".join(fixable))
          print(f"Audited {len(got)} packages")
          PY
```

- The completeness check is what exposes silently dropped requirements; keep it even after stripping markers.
- A package locked at two versions under different markers appears twice after stripping. If pip-audit rejects the duplicate, the job fails closed; audit those versions from separate files.
- Unfixed advisories warn instead of failing, so a disclosure with no release cannot block every merge. Review them when a fix ships.

## Performance and UX Evidence

- Run performance budget tests in their own step without coverage tracing, which distorts timings.
- Upload UX screenshots (both color themes) as a workflow artifact on every PR, so a reviewer can see the change without running it.
