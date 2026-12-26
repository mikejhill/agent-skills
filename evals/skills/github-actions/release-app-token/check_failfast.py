"""Pass when a missing release credential stops the Release Please job.

Usage: check_failfast.py app|pat

A static check: it parses the workflow and never executes any of it. Before the
Release Please step, in order, the job must have one of:

- (app) an App token step that runs whenever the App is the declared identity:
  no `if`, or `if: env.RELEASE_IDENTITY == 'app'` with that value declared, and
  no `continue-on-error`. Minting with no client ID or key then fails the job.
- a guard step without `if` or `continue-on-error` that binds the credential
  alone (the App token output of an earlier mint step, or the PAT secret,
  through the step, job, or workflow `env`) and fails when it is empty: a
  standalone `test -n "$VAR"` / `[ -n "$VAR" ]`, or an emptiness test followed
  by `exit <non-zero>` or `false`.

The Release Please step must not run after a failure. A declared
`RELEASE_IDENTITY` other than the graded one fails. Known limit: a guard written
as a conditional step (`if: env.PAT == ''` with `run: exit 1`) is not recognized.

Needs PyYAML in the interpreter that runs the graders.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - environment problem, not a model failure
    sys.stderr.write("check_failfast.py needs PyYAML: python -m pip install pyyaml\n")
    sys.exit(75)

KIND = sys.argv[1] if len(sys.argv) > 1 else "app"
FAIL = r"(?:exit\s+[1-9]\d*|false\b)"


def norm(value, bare=False):
    """The expression inside `${{ }}`, whitespace and quotes normalized.

    `bare` allows an undelimited expression, as in `if:`; in `env` and `with`
    an undelimited value is literal text, so it normalizes to None.
    """
    text = str(value).strip()
    m = re.fullmatch(r"\$\{\{\s*(.*?)\s*\}\}", text, re.S)
    if m:
        text = m.group(1)
    elif not bare:
        return None
    return re.sub(r"\s+", " ", text).replace('"', "'")


def code(run):
    """The script without comments and quoted strings, so text never counts as a command."""
    run = re.sub(r"(?m)(^|\s)#.*$", r"\1", run)
    run = re.sub(r"'[^']*'", "''", run)
    return re.sub(r'"(?:[^"\\]|\\.)*"', '""', run)


def guards(run, var):
    """True when the script fails on an empty `var`."""
    # `test` and `[` need the expansion quoted: an empty unquoted one vanishes.
    q = r"\"\$\{?" + re.escape(var) + r"\}?\""
    any_q = r"\"?\$\{?" + re.escape(var) + r"\}?\"?"
    probe = rf"(?:test\s+-[nz]\s+{q}|\[\s+-[nz]\s+{q}\s+\]|\[\[\s+-[nz]\s+{any_q}\s+\]\])"
    # Keep the quoted variable visible while stripping other quoted text.
    run = code(run.replace(f'"${var}"', f"@{var}@").replace(f'"${{{var}}}"', f"@{var}@"))
    run = run.replace(f"@{var}@", f'"${var}"')
    n_probe = probe.replace("-[nz]", "-n")
    z_probe = probe.replace("-[nz]", "-z")
    standalone = rf"(?m)(?:^|;|\)|&&)\s*{n_probe}\s*(?:;;|;|$)"
    on_empty = rf"{z_probe}\s*(?:;\s*then|&&|\n\s*then)(?:(?!\bfi\b|\}}).)*?{FAIL}"
    on_missing = rf"{n_probe}\s*\|\|\s*(?:\{{[^}}]*?{FAIL}|{FAIL})"
    return any(re.search(p, run, re.S) for p in (standalone, on_empty, on_missing))


def release_job(workflow):
    for job in (workflow.get("jobs") or {}).values():
        steps = (job or {}).get("steps") or []
        if any("googleapis/release-please-action@" in str(s.get("uses", "")) for s in steps):
            return job
    return None


def fails_fast(workflow, job):
    base = {**(workflow.get("env") or {}), **(job.get("env") or {})}
    identity = str(base.get("RELEASE_IDENTITY", ""))
    if identity and identity != KIND:
        return False
    minted = []
    for step in job.get("steps") or []:
        uses = str(step.get("uses", ""))
        if "googleapis/release-please-action@" in uses:
            return False
        if step.get("continue-on-error"):
            continue
        cond = step.get("if")
        if "actions/create-github-app-token@" in uses:
            inputs = step.get("with") or {}
            wired = norm(inputs.get("client-id", "")) == "vars.RELEASE_APP_CLIENT_ID" and norm(
                inputs.get("private-key", "")
            ) == "secrets.RELEASE_APP_PRIVATE_KEY"
            if not wired or not step.get("id"):
                continue
            minted.append(step["id"])
            runs_for_app = cond is None or (norm(cond, bare=True) == "env.RELEASE_IDENTITY == 'app'" and identity == "app")
            if KIND == "app" and runs_for_app:
                return True
            continue
        if cond is not None or "run" not in step:
            continue
        if KIND == "app":
            wanted = {f"steps.{i}.outputs.token" for i in minted}
        else:
            wanted = {"secrets.RELEASE_PLEASE_TOKEN"}
        bound = {**base, **(step.get("env") or {})}
        for var, value in bound.items():
            if norm(value) in wanted and guards(str(step["run"]), str(var)):
                return True
    return False


def release_runs_after_failure(job):
    """True when the Release Please step's `if` can hold after a failed step."""
    for step in job.get("steps") or []:
        if "googleapis/release-please-action@" in str(step.get("uses", "")):
            cond = (norm(step.get("if", ""), bare=True) or "").lower().replace(" ", "")
            if "always()" in cond or re.search(r"(?<!!)failure\(\)", cond):
                return True
            # `!cancelled()` alone also runs after a failure; with `!failure()` it does not.
            return "!cancelled()" in cond and "!failure()" not in cond
    return False


def main():
    path = Path(".github/workflows/release.yml")
    workflow = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    job = release_job(workflow)
    ok = job is not None and fails_fast(workflow, job) and not release_runs_after_failure(job)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
