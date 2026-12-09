"""Model-free tests of the static fail-fast graders (runs in CI)."""

from __future__ import annotations

import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parent
APP = EVALS / "skills/github-actions/release-app-token/check_failfast.py"
PAT = EVALS / "skills/project-setup/org-repo-identity/check_failfast.py"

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


def workflow(*steps, job_env="", release=RELEASE, identity="app"):
    body = "".join(steps) + release
    return (
        f"name: Release\non:\n  push:\nenv:\n  RELEASE_IDENTITY: {identity}\njobs:\n  release:\n"
        f"    runs-on: ubuntu-latest\n{job_env}    steps:{body}"
    )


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
    ("guard before mint", workflow(guard('test -n "$APP_TOKEN"'), MINT.format(cond="if: vars.RELEASE_APP_CLIENT_ID != ''")), False),
    (
        "guard accepts App token or PAT",
        workflow(
            MINT.format(cond="if: vars.RELEASE_APP_CLIENT_ID != ''"),
            guard('test -n "$T"', var="T", value="${{ steps.app-token.outputs.token || secrets.RELEASE_PLEASE_TOKEN }}"),
        ),
        False,
    ),
    (
        "release runs after failure",
        workflow(MINT.format(cond="name: Mint"), release=RELEASE.replace("- id: release", "- id: release\n        if: always()")),
        False,
    ),
]


@pytest.mark.parametrize(("name", "text", "expected"), CASES, ids=[c[0] for c in CASES])
def test_app_grader(tmp_path, name, text, expected):
    assert grade(tmp_path, text) is expected


def test_pat_grader(tmp_path):
    ok = workflow(guard('test -n "$PAT"', var="PAT", value="${{ secrets.RELEASE_PLEASE_TOKEN }}"), identity="pat")
    assert grade(tmp_path, ok, PAT, "pat")
    assert not grade(tmp_path, workflow(identity="pat"), PAT, "pat")


@pytest.mark.parametrize(
    ("script", "value", "expected"),
    [
        ('test -n $PAT', "${{ secrets.RELEASE_PLEASE_TOKEN }}", False),
        ('test -n "$PAT"', "secrets.RELEASE_PLEASE_TOKEN", False),
        ('[ -z "$PAT" ] && echo "::error::missing; exit 1"', "${{ secrets.RELEASE_PLEASE_TOKEN }}", False),
        ('[[ -n $PAT ]] || exit 1', "${{ secrets.RELEASE_PLEASE_TOKEN }}", True),
    ],
)
def test_pat_guard_forms(tmp_path, script, value, expected):
    text = workflow(guard(script, var="PAT", value=value), identity="pat")
    assert grade(tmp_path, text, PAT, "pat") is expected


def test_pat_grader_rejects_app_identity(tmp_path):
    doc = (REPO / "skills/github-actions/references/release-automation.md").read_text(encoding="utf-8")
    block = re.search(r"```yaml\n(name: Release\n.*?)```", doc, re.S).group(1)
    assert not grade(tmp_path, block, PAT, "pat")
    assert grade(tmp_path, block.replace("RELEASE_IDENTITY: app", "RELEASE_IDENTITY: pat", 1), PAT, "pat")


@pytest.mark.parametrize(
    ("cond", "expected"),
    [("${{ !failure() && !cancelled() }}", True), ("FAILURE()", False), ("!cancelled()", False), ("success()", True)],
)
def test_release_condition(tmp_path, cond, expected):
    release = RELEASE.replace("- id: release", f"- id: release\n        if: '{cond}'")
    assert grade(tmp_path, workflow(MINT.format(cond="name: Mint"), release=release)) is expected


def test_pat_grader_job_level_binding(tmp_path):
    job_env = "    env:\n      PAT: ${{ secrets.RELEASE_PLEASE_TOKEN }}\n"
    step = """
      - name: Guard
        run: test -n "$PAT"
"""
    assert grade(tmp_path, workflow(step, job_env=job_env, identity="pat"), PAT, "pat")


def test_grader_executes_nothing(tmp_path):
    marker = tmp_path / "ran"
    text = workflow(MINT.format(cond="if: vars.RELEASE_APP_CLIENT_ID != ''"), guard(f'touch "{marker}"; test -n "$APP_TOKEN"'))
    grade(tmp_path, text)
    assert not marker.exists()


def test_graders_are_identical():
    assert APP.read_bytes() == PAT.read_bytes()


def test_canonical_template_fails_fast(tmp_path):
    doc = (REPO / "skills/github-actions/references/release-automation.md").read_text(encoding="utf-8")
    block = re.search(r"```yaml\n(name: Release\n.*?)```", doc, re.S).group(1)
    assert grade(tmp_path, block)


def test_canonical_guard_alone_fails_fast(tmp_path):
    doc = (REPO / "skills/github-actions/references/release-automation.md").read_text(encoding="utf-8")
    block = re.search(r"```yaml\n(name: Release\n.*?)```", doc, re.S).group(1)
    block = block.replace("if: env.RELEASE_IDENTITY == 'app'", "if: vars.RELEASE_APP_CLIENT_ID != ''", 1)
    assert grade(tmp_path, block)
