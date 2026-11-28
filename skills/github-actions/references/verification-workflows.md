# Verification Workflows

Security analysis and slow quality signals that sit beside CI.

| Workflow | File | Trigger | Gate |
| --- | --- | --- | --- |
| CodeQL | `codeql.yml` | `pull_request`, `merge_group`, default-branch `push`, weekly `schedule`, `workflow_dispatch` | Code-scanning merge protection |
| Mutation testing | `mutation.yml` | Weekly `schedule`, `workflow_dispatch` | None. Opens or closes issues |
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
  group: codeql-${{ github.event.pull_request.number || github.ref }}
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
      - uses: actions/checkout@v6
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
- Use an advanced workflow like this one, not default setup, when the release PR pattern dispatches CodeQL: default setup cannot be dispatched.

## Mutation Testing

Mutation testing is slow. Keep it off the PR path: a scheduled run on the default branch scores the suite, and issues track gaps for later work.

```yaml
name: Mutation testing

on:
  schedule:
    - cron: "17 5 * * 1"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: mutation
  cancel-in-progress: false

env:
  MUTATION_FLOOR: "80"

jobs:
  mutate:
    if: github.ref == format('refs/heads/{0}', github.event.repository.default_branch)
    runs-on: ubuntu-latest
    timeout-minutes: 120
    outputs:
      verdict: ${{ steps.score.outputs.verdict }}
    steps:
      - uses: actions/checkout@v6
        with:
          persist-credentials: false
      # INSERT: toolchain setup.
      - name: Baseline suite passes
        run: ./run-unit-tests          # placeholder
      - name: Mutate
        id: run
        continue-on-error: true        # the score step classifies the outcome
        # Placeholder. Map the tool's documented exit codes so surviving mutants
        # still succeed here (cargo-mutants exits 2 for survivors); fail only
        # when the run is incomplete.
        run: ./run-mutation-tool
      - name: Score
        id: score
        if: always()
        env:
          RUN_OUTCOME: ${{ steps.run.outcome }}
        run: |
          # Placeholder: exit 0 at or above the floor, 1 below it, 2 if results are invalid.
          set +e; ./score-mutants --floor "$MUTATION_FLOOR" >> "$GITHUB_STEP_SUMMARY"; code=$?; set -e
          [ "$RUN_OUTCOME" != success ] && code=2
          case $code in
            0) echo verdict=pass ;;
            1) echo verdict=below-floor ;;
            *) echo verdict=execution-failure ;;
          esac >> "$GITHUB_OUTPUT"
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: mutation-results
          path: mutants/
          retention-days: 30

  alert:
    needs: mutate
    if: always() && needs.mutate.result != 'skipped'
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      issues: write
    steps:
      - env:
          GH_TOKEN: ${{ github.token }}
          VERDICT: ${{ needs.mutate.outputs.verdict || 'execution-failure' }}
          RUN_URL: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}
        run: |
          raise() {  # label, title: comment on the open issue or create one
            gh label create "$1" --repo "$GITHUB_REPOSITORY" --color B60205 2>/dev/null || true
            n=$(gh issue list --repo "$GITHUB_REPOSITORY" --label "$1" --state open --json number --jq '.[0].number')
            body="$2 on $GITHUB_SHA. Run: $RUN_URL"
            if [ -n "$n" ]; then gh issue comment "$n" --repo "$GITHUB_REPOSITORY" --body "$body"
            else gh issue create --repo "$GITHUB_REPOSITORY" --label "$1" --title "$2" --body "$body"; fi
          }
          clear_alert() {
            for n in $(gh issue list --repo "$GITHUB_REPOSITORY" --label "$1" --state open --json number --jq '.[].number'); do
              gh issue close "$n" --repo "$GITHUB_REPOSITORY" --comment "Resolved by $RUN_URL"
            done
          }
          case "$VERDICT" in
            pass) clear_alert mutation-score; clear_alert mutation-run-failure ;;
            below-floor) clear_alert mutation-run-failure; raise mutation-score "Mutation score below the floor" ;;
            *) raise mutation-run-failure "Mutation testing did not complete" ;;
          esac
```

- Three verdicts, two issue labels. A crashed or incomplete run is never scored and never closes the score issue.
- At or above the floor passes; survivors stay in the uploaded report.
- One open issue per label. Later runs comment on it; a passing run closes it with the run link.
- Verify the unmutated baseline first, so a broken suite is reported as an execution failure, not a low score.
- Fix survivors retroactively: take the open issue as work, kill or justify survivors, and raise the floor as the score rises.
- Use incremental or cached mutation where the tool supports it, and split by module when a run nears the timeout.

## Dependency Audit

Audit the project's locked dependencies, not the audit tool's own environment, and apply the gate to structured output rather than the scanner's exit code (most exit nonzero for any finding): `uv export --frozen --no-emit-project --format requirements-txt -o audit.txt && uvx pip-audit --disable-pip --require-hashes -r audit.txt`, `npm audit --omit=dev`, `cargo audit`, or `osv-scanner --lockfile=<file>`. Bare `uvx pip-audit` scans only its isolated tool environment. Use `--no-emit-workspace` too when the project has local workspace members, which have no registry hash. Fail on known vulnerabilities with a fix available (for pip-audit: `-f json -o audit.json`, then require valid JSON with one record per exported dependency and no unexpected `skip_reason`, and only then fail when any `vulns[].fix_versions` is nonempty). pip-audit exits 1 for both findings and fatal errors, so a missing or incomplete report is a scanner failure, never a pass. Record accepted exceptions with an expiry next to the config.

## Performance and UX Evidence

- Run performance budget tests in their own step without coverage tracing, which distorts timings.
- Upload UX screenshots (both color themes) as a workflow artifact on every PR, so a reviewer can see the change without running it.
