# Verification Workflows

Security analysis and slow quality signals that sit beside CI.

| Workflow | File | Trigger | Gate |
| --- | --- | --- | --- |
| CodeQL | `codeql.yml` | `pull_request`, `merge_group`, default-branch `push`, weekly `schedule`, `workflow_dispatch` | Code-scanning merge protection |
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
- Use an advanced workflow like this one, not default setup, when the release PR pattern dispatches CodeQL: default setup cannot be dispatched.

## Mutation Testing

Mutation testing is slow, so it never blocks a merge or a release. Three non-blocking parts still make sure gaps get fixed:

| Part | Where | Effect |
| --- | --- | --- |
| Diff run | `mutation-pr.yml` on each PR, not a required check | Survivors in changed lines appear as annotations while the author still has context |
| Full run | `mutation.yml`, weekly on the default branch | Scores the suite against `.mutation-floor`; below the floor opens an `agent-ready` issue listing survivors; a rising score opens a PR that raises the floor |
| Floor guard | `mutation-floor.yml`, a required check | A PR that makes `.mutation-floor` invalid fails; one that lowers it fails unless it carries the `floor-decrease` label |

The floor lives in a tracked file (`.mutation-floor`, one number), so raising and lowering it are ordinary reviewed commits.

### Full run

```yaml
name: Mutation testing

on:
  schedule:
    - cron: "17 5 * * 1"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  # Per ref: a branch dispatch never displaces the pending weekly run.
  group: mutation-${{ github.ref }}
  cancel-in-progress: false

env:
  RATCHET_MARGIN: "3"   # points kept below a new score when the floor rises
  OVERDUE_DAYS: "14"    # an open score issue older than this gets the overdue label

jobs:
  # A dispatch from a branch scores it (for example before merging a rewrite);
  # only default-branch runs touch issues or the floor.
  mutate:
    runs-on: ubuntu-latest
    timeout-minutes: 120
    outputs:
      verdict: ${{ steps.score.outputs.verdict }}
      score: ${{ steps.score.outputs.score }}
      floor: ${{ steps.score.outputs.floor }}
    steps:
      - uses: actions/checkout@v7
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
          raw=$(cat .mutation-floor 2>/dev/null || true)
          # Exactly one number, surrounding whitespace allowed.
          [[ "$raw" =~ ^[[:space:]]*([0-9]+(\.[0-9]+)?)[[:space:]]*$ ]] && floor=${BASH_REMATCH[1]} || floor=""
          if [ -z "$floor" ] || awk -v f="$floor" 'BEGIN { exit !(f > 100) }'; then
            echo "verdict=execution-failure" >> "$GITHUB_OUTPUT"
            echo "::error::.mutation-floor must hold one number from 0 to 100, found '$raw'"; exit 1
          fi
          # Placeholder: print the score (0-100) and write one "- path:line: mutant"
          # line per survivor to survivors.md; exit nonzero if results are invalid.
          set +e; score=$(./score-mutants --survivors survivors.md); code=$?; set -e
          if [ "$RUN_OUTCOME" != success ] || [ "$code" != 0 ] || [ -z "$score" ]; then verdict=execution-failure
          elif awk -v s="$score" -v f="$floor" 'BEGIN { exit !(s >= f) }'; then verdict=pass
          else verdict=below-floor; fi
          { echo "verdict=$verdict"; echo "score=$score"; echo "floor=$floor"; } >> "$GITHUB_OUTPUT"
          { echo "Mutation score: ${score:-none} (floor $floor, $verdict)"; echo; cat survivors.md 2>/dev/null; } >> "$GITHUB_STEP_SUMMARY"
          # An incomplete run is red on every ref, so a branch dispatch never looks like a measurement.
          [ "$verdict" != execution-failure ] || { echo "::error::Mutation testing produced no valid score"; exit 1; }
      - uses: actions/upload-artifact@v7
        if: always()
        with:
          name: mutation-results
          path: |
            mutants/
            survivors.md
          retention-days: 30

  alert:
    needs: mutate
    if: >-
      always() && needs.mutate.result != 'skipped' &&
      github.ref == format('refs/heads/{0}', github.event.repository.default_branch)
    runs-on: ubuntu-latest
    timeout-minutes: 5
    environment: main       # holds the App key or PAT; default branch only
    permissions:
      issues: write
    steps:
      # Issues created with GITHUB_TOKEN start no workflows. A label-triggered agent
      # queue needs the App token (the App must have Issues: write) or the release PAT;
      # a polling queue works with any of them.
      - id: app-token
        if: vars.RELEASE_APP_CLIENT_ID != ''
        uses: actions/create-github-app-token@v3
        with:
          client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
          private-key: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}
          permission-issues: write
      - uses: actions/download-artifact@v8
        if: needs.mutate.outputs.verdict == 'below-floor'
        continue-on-error: true        # the issue still opens without the survivor list
        with:
          name: mutation-results
      - env:
          GH_TOKEN: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN || github.token }}
          VERDICT: ${{ needs.mutate.outputs.verdict || 'execution-failure' }}
          SCORE: ${{ needs.mutate.outputs.score }}
          FLOOR: ${{ needs.mutate.outputs.floor }}
          RUN_URL: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}
        run: |
          repo=$GITHUB_REPOSITORY
          for l in mutation-score mutation-run-failure agent-ready overdue; do
            gh label create "$l" --repo "$repo" --color B60205 2>/dev/null || true
          done
          raise() {  # label, title, body: refresh the open issue or create one
            n=$(gh issue list --repo "$repo" --label "$1" --state open --json number --jq '.[0].number // empty')
            if [ -z "$n" ]; then
              gh issue create --repo "$repo" --label "$1" --label agent-ready --title "$2" --body "$3"
              return
            fi
            gh issue edit "$n" --repo "$repo" --body "$3"
            gh issue comment "$n" --repo "$repo" --body "Still open on $GITHUB_SHA. Run: $RUN_URL"
            created=$(gh issue view "$n" --repo "$repo" --json createdAt --jq .createdAt)
            if [ $(( $(date +%s) - $(date -d "$created" +%s) )) -gt $(( OVERDUE_DAYS * 86400 )) ]; then
              gh issue edit "$n" --repo "$repo" --add-label overdue
            fi
          }
          clear_alert() {
            for n in $(gh issue list --repo "$repo" --label "$1" --state open --json number --jq '.[].number'); do
              gh issue close "$n" --repo "$repo" --comment "Resolved by $RUN_URL"
            done
          }
          case "$VERDICT" in
            pass) clear_alert mutation-score; clear_alert mutation-run-failure ;;
            below-floor)
              clear_alert mutation-run-failure
              body="Score $SCORE is below the floor $FLOOR on $GITHUB_SHA. Run: $RUN_URL

          Kill or justify each survivor below, in a PR that links this issue. The next run at or above the floor closes it.

          $(head -c 60000 survivors.md 2>/dev/null || echo "Survivor list unavailable; see the run's summary.")"
              raise mutation-score "Mutation score below the floor" "$body" ;;
            *) raise mutation-run-failure "Mutation testing did not complete" "No valid score on $GITHUB_SHA. Run: $RUN_URL" ;;
          esac

  ratchet:
    needs: mutate
    if: >-
      needs.mutate.outputs.verdict == 'pass' &&
      github.ref == format('refs/heads/{0}', github.event.repository.default_branch)
    runs-on: ubuntu-latest
    timeout-minutes: 10
    environment: main       # holds the App key or PAT; default branch only
    steps:
      # A PR opened with GITHUB_TOKEN gets no checks, so the ratchet needs the App or the PAT.
      - id: app-token
        if: vars.RELEASE_APP_CLIENT_ID != ''
        uses: actions/create-github-app-token@v3
        with:
          client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}
          private-key: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}
          permission-contents: write
          permission-pull-requests: write
      - id: bot
        env:
          BOT_TOKEN: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN }}
        run: echo "has_token=$([ -n "$BOT_TOKEN" ] && echo true || echo false)" >> "$GITHUB_OUTPUT"
      - uses: actions/checkout@v7
        if: steps.bot.outputs.has_token == 'true'
        with:
          token: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN }}
      - env:
          GH_TOKEN: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN }}
          SCORE: ${{ needs.mutate.outputs.score }}
          FLOOR: ${{ needs.mutate.outputs.floor }}
        run: |
          new=$(awk -v s="$SCORE" -v m="$RATCHET_MARGIN" 'BEGIN { printf "%d", s - m }')
          awk -v n="$new" -v f="$FLOOR" 'BEGIN { exit !(n > f) }' || { echo "Floor $FLOOR stays"; exit 0; }
          [ -z "$GH_TOKEN" ] && { echo "::warning::Raise .mutation-floor to $new (no App token or PAT for a PR)"; exit 0; }
          git switch -C mutation-floor
          echo "$new" > .mutation-floor
          git -c user.name="mutation-ratchet" -c user.email="mutation-ratchet@users.noreply.github.com" \
            commit -am "test: raise mutation floor to $new"
          git push --force origin mutation-floor
          title="test: raise mutation floor to $new"
          body="Weekly score $SCORE; the floor rises from $FLOOR to $new, keeping a $RATCHET_MARGIN-point margin."
          gh pr create --head mutation-floor --title "$title" --body "$body" 2>/dev/null \
            || gh pr edit mutation-floor --title "$title" --body "$body"
          method=$(gh api "repos/$GITHUB_REPOSITORY" --jq 'if .allow_squash_merge then "--squash" elif .allow_rebase_merge then "--rebase" else "" end')
          { [ -n "$method" ] && gh pr merge mutation-floor --auto "$method"; } \
            || echo "::notice::Auto-merge unavailable; merge the floor PR when green"
```

- Three verdicts, two issue labels. A crashed or incomplete run is never scored, never closes the score issue, and never raises the floor.
- At or above the floor passes; survivors stay in the uploaded report and the job summary.
- Route alerts by label only. Never assign a person or @mention one in the title or body: each assignment and mention emails them. Whoever works the queue filters on the labels.
- One open issue per label. Later runs refresh its body and comment; a passing run closes it with the run link. An issue open past `OVERDUE_DAYS` gets the `overdue` label.
- `agent-ready` marks the issue as a self-contained task: whatever works the repository's agent queue (a scheduled agent task, or an agent workflow triggered by the label) takes it and opens a PR that kills or justifies each survivor. Justify an equivalent mutant with the tool's skip annotation and a reason, not by deleting the mutant from the report.
- Verify the unmutated baseline first, so a broken suite is reported as an execution failure, not a low score.
- The ratchet only moves the floor up, by PR, with the same App identity releases use. A full rewrite can lower the score legitimately; that PR lowers `.mutation-floor` itself and carries the `floor-decrease` label.
- Use incremental or cached mutation where the tool supports it, and split by module when a run nears the timeout.

### Diff run on pull requests

Mutate only what the PR changes, so it finishes in minutes. Keep it out of `ci-pass` and out of required checks; it reports, it does not gate.

```yaml
name: Mutation (PR diff)

on:
  pull_request:

permissions:
  contents: read

concurrency:
  group: mutation-pr-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  diff:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 2               # the merge commit and its base parent
          persist-credentials: false
      # INSERT: toolchain setup.
      - name: Mutate changed lines
        run: |
          git diff HEAD^1 HEAD > pr.diff
          # Placeholder: mutate only what pr.diff touches (cargo-mutants --in-diff pr.diff;
          # otherwise the changed source files). Report each survivor as
          # "::warning file=<path>,line=<n>::<mutant>" and in $GITHUB_STEP_SUMMARY.
          # Exit 0 with survivors; fail only when the run itself fails.
          ./run-mutation-tool --diff pr.diff
```

- Skip quickly when the diff touches no source files.
- Survivors here are advice. The weekly run is the record, and its issue is the work item.

### Floor guard

Its own small workflow, so label changes re-evaluate it without rerunning CI. Require its `mutation-floor` check next to `ci-pass`.

```yaml
name: Mutation floor

on:
  pull_request:
    types: [opened, synchronize, reopened, labeled, unlabeled]
  merge_group:   # the floor was checked on the PR; report success for the queue

permissions:
  contents: read

concurrency:
  group: mutation-floor-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: true

jobs:
  mutation-floor:
    name: mutation-floor
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      contents: read
      pull-requests: read
    steps:
      - uses: actions/checkout@v7
        if: github.event_name == 'pull_request'
        with:
          fetch-depth: 2               # the merge commit and its base parent
          persist-credentials: false
      - if: github.event_name == 'pull_request'
        env:
          GH_TOKEN: ${{ github.token }}
          NUMBER: ${{ github.event.pull_request.number }}
        run: |
          # Prints the one number in the text (surrounding whitespace allowed) if it is 0-100.
          floor_of() {
            [[ "$1" =~ ^[[:space:]]*([0-9]+(\.[0-9]+)?)[[:space:]]*$ ]] || return 1
            awk -v f="${BASH_REMATCH[1]}" 'BEGIN { exit !(f <= 100) }' && echo "${BASH_REMATCH[1]}"
          }
          raw=$(cat .mutation-floor 2>/dev/null || true)
          new=$(floor_of "$raw") || { echo "::error::.mutation-floor must hold one number from 0 to 100, found '$raw'"; exit 1; }
          old=$(floor_of "$(git show HEAD^1:.mutation-floor 2>/dev/null)") || { echo "No valid floor on the base; nothing to compare"; exit 0; }
          if awk -v o="$old" -v n="$new" 'BEGIN { exit !(n < o) }'; then
            # Current labels, not the event payload, so a rerun after removal fails; fail closed.
            labels=$(gh pr view "$NUMBER" --repo "$GITHUB_REPOSITORY" --json labels --jq '.labels[].name') \
              || { echo "::error::Could not read the PR's labels"; exit 1; }
            grep -qx floor-decrease <<< "$labels" && { echo "::warning::Mutation floor lowered from $old to $new (floor-decrease)"; exit 0; }
            echo "::error::.mutation-floor dropped from $old to $new. Explain why in the PR and add the floor-decrease label."
            exit 1
          fi
```

- The `labeled` and `unlabeled` events start a fresh run, and the job reads the PR's current labels, so adding the label approves the decrease and removing it withdraws approval, even for a rerun of an older job.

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
      - uses: astral-sh/setup-uv@v10.4.0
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
