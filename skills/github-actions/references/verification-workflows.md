# Verification Workflows

Security analysis and slow quality signals that sit beside CI. The mutation testing workflows are in mutation-testing.md.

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
