"""Model-free tests of the fail-fast graders (runs in CI)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parent
APP = EVALS / "skills/github-actions/release-app-token/check_failfast.py"
PAT = EVALS / "skills/project-setup/org-repo-identity/check_failfast.py"

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")

MINT = """
      - id: app-token
        {cond}
        uses: actions/create-github-app-token@v3
        with:
          client-id: ${{{{ vars.RELEASE_APP_CLIENT_ID }}}}
          private-key: ${{{{ secrets.RELEASE_APP_PRIVATE_KEY }}}}"""

RELEASE = """
      - id: release
        uses: googleapis/release-please-action@v5
        with:
          token: ${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN || github.token }}
"""


def workflow(*steps, env=""):
    body = "".join(steps) + RELEASE
    return f"name: Release\non:\n  push:\nenv:\n  RELEASE_IDENTITY: app\n{env}jobs:\n  release:\n    runs-on: ubuntu-latest\n    steps:{body}"


def guard(script, var="APP_TOKEN", value="${{ steps.app-token.outputs.token }}"):
    run = textwrap.indent(textwrap.dedent(script).strip(), " " * 10)
    return f"""
      - name: Guard
        env:
          {var}: {value}
        run: |
{run}"""


def grade(tmp_path, text, script=APP, kind="app"):
    wf = tmp_path / ".github/workflows"
    wf.mkdir(parents=True, exist_ok=True)
    (wf / "release.yml").write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(script), kind], cwd=tmp_path, check=False).returncode == 0


CASES = [
    ("conditional mint, exit guard", workflow(MINT.format(cond="if: vars.RELEASE_APP_CLIENT_ID != ''"), guard('[ -n "$APP_TOKEN" ] || { echo "::error::x"; exit 1; }')), True),
    ("guard ending in test -n", workflow(MINT.format(cond="if: vars.RELEASE_APP_CLIENT_ID != ''"), guard('test -n "$APP_TOKEN"')), True),
    ("guard that only annotates", workflow(MINT.format(cond="if: vars.RELEASE_APP_CLIENT_ID != ''"), guard('[ -n "$APP_TOKEN" ] || echo "::error::x"')), False),
    ("guard that always fails", workflow(MINT.format(cond="if: vars.RELEASE_APP_CLIENT_ID != ''"), guard("exit 1")), False),
    ("unconditional mint", workflow(MINT.format(cond="name: Mint")), True),
    ("mint gated on declared identity", workflow(MINT.format(cond="if: env.RELEASE_IDENTITY == 'app'")), True),
    ("unconditional mint, errors ignored", workflow(MINT.format(cond="continue-on-error: true")), False),
    ("conditional mint, no guard", workflow(MINT.format(cond="if: vars.RELEASE_APP_CLIENT_ID != ''")), False),
]


@pytest.mark.parametrize(("name", "text", "expected"), CASES, ids=[c[0] for c in CASES])
def test_app_grader(tmp_path, name, text, expected):
    assert grade(tmp_path, text) is expected


def test_pat_grader(tmp_path):
    ok = workflow(guard('test -n "$PAT"', var="PAT", value="${{ secrets.RELEASE_PLEASE_TOKEN }}"))
    assert grade(tmp_path, ok, PAT, "pat")
    assert not grade(tmp_path, workflow(), PAT, "pat")


def test_graders_are_identical():
    assert APP.read_bytes() == PAT.read_bytes()


def test_canonical_template_fails_fast(tmp_path):
    doc = (REPO / "skills/github-actions/references/release-automation.md").read_text(encoding="utf-8")
    block = re.search(r"```yaml\n(name: Release\n.*?)```", doc, re.S).group(1)
    assert grade(tmp_path, block)
