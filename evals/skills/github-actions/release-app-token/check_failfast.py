"""Pass when a missing release credential stops the Release Please job.

Usage: check_failfast.py app|pat

For each step before Release Please in the job that runs it, the workflow's
expressions are evaluated twice: with the credential missing and with it set.
The job fails fast when, with the credential missing, some step that runs and
cannot be ignored (no continue-on-error) fails, while with it set the same step
passes. A guard's `run` script is executed with `bash -e`, as Actions runs it.
An App token step counts as failing when it runs with no client ID or key.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

KIND = sys.argv[1] if len(sys.argv) > 1 else "app"
EXPR = re.compile(r"\$\{\{\s*(.*?)\s*\}\}", re.S)


class Scope:
    def __init__(self, env, app_ids, present):
        self.env = env
        self.app_ids = app_ids
        self.present = present

    def ref(self, name):
        name = name.strip()
        if len(name) >= 2 and name[0] == name[-1] and name[0] in "'\"":
            return name[1:-1]
        if name in ("true", "false"):
            return "true" if name == "true" else ""
        if name in ("github.token", "secrets.GITHUB_TOKEN"):
            return "ghs_default"
        m = re.fullmatch(r"steps\.([\w-]+)\.outputs\.token", name)
        if m:
            return "tok" if (KIND == "app" and self.present and m.group(1) in self.app_ids) else ""
        if name == "secrets.RELEASE_PLEASE_TOKEN":
            return "tok" if (KIND == "pat" and self.present) else ""
        if name in ("secrets.RELEASE_APP_PRIVATE_KEY", "vars.RELEASE_APP_CLIENT_ID"):
            return "set" if (KIND == "app" and self.present) else ""
        if name.startswith("env."):
            return str(self.env.get(name[4:], ""))
        if name.startswith(("secrets.", "vars.")):
            return ""
        return "set"  # other contexts (github.*, other step outputs) are present

    def eval(self, expr):
        expr = expr.strip()
        if expr.startswith("(") and expr.endswith(")"):
            expr = expr[1:-1]
        if "||" in expr:
            for part in expr.split("||"):
                value = self.eval(part)
                if value:
                    return value
            return ""
        if "&&" in expr:
            value = ""
            for part in expr.split("&&"):
                value = self.eval(part)
                if not value:
                    return ""
            return value
        for op in ("!=", "=="):
            if op in expr:
                left, right = expr.split(op, 1)
                same = self.eval(left) == self.eval(right)
                return "true" if same == (op == "==") else ""
        if expr.startswith("!"):
            return "" if self.eval(expr[1:]) else "true"
        return self.ref(expr)

    def render(self, text):
        return EXPR.sub(lambda m: self.eval(m.group(1)), str(text))

    def condition(self, cond):
        if cond is None:
            return True
        cond = str(cond).strip()
        m = EXPR.fullmatch(cond)
        return bool(self.eval(m.group(1) if m else cond))


def step_fails(step, scope):
    """True when the step runs, cannot be ignored, and fails in this scope."""
    if step.get("continue-on-error") or not scope.condition(step.get("if")):
        return False
    uses = str(step.get("uses", ""))
    if "actions/create-github-app-token@" in uses:
        inputs = step.get("with") or {}
        return not scope.render(inputs.get("client-id", "")) or not scope.render(inputs.get("private-key", ""))
    if "run" not in step:
        return False
    env = dict(scope.env)
    env.update({k: scope.render(v) for k, v in (step.get("env") or {}).items()})
    proc = subprocess.run(
        ["bash", "-e", "-c", scope.render(step["run"])],
        env={"PATH": os.environ.get("PATH", ""), "GITHUB_OUTPUT": os.devnull, **env},
        capture_output=True,
        timeout=20,
        check=False,
    )
    return proc.returncode != 0


def fails_fast(workflow, job):
    base = {k: str(v) for k, v in {**(workflow.get("env") or {}), **(job.get("env") or {})}.items()}
    app_ids = [
        s.get("id")
        for s in job.get("steps") or []
        if "actions/create-github-app-token@" in str(s.get("uses", "")) and s.get("id")
    ]
    missing = Scope(base, app_ids, present=False)
    present = Scope(base, app_ids, present=True)
    for step in job.get("steps") or []:
        if "googleapis/release-please-action@" in str(step.get("uses", "")):
            return False
        if step_fails(step, missing) and not step_fails(step, present):
            return True
    return False


def main():
    path = Path(".github/workflows/release.yml")
    workflow = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for job in (workflow.get("jobs") or {}).values():
        if any("googleapis/release-please-action@" in str(s.get("uses", "")) for s in job.get("steps") or []):
            return 0 if fails_fast(workflow, job) else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
