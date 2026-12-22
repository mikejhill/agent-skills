"""Model-free tests of the SHA-pinning graders' parsers (runs in CI; no network)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parents[1]
WORKFLOW = EVALS / "skills/github-actions/sha-pinned-ci/check.py"
POLICY = EVALS / "skills/project-setup/actions-policy/check_command.py"
P = "-F enabled=true -f allowed_actions=all -F sha_pinning_required=true"
E = "repos/o/r/actions/permissions"


@pytest.mark.parametrize(("answer", "ok"), [
    (f"gh api -X PUT {E} {P}\ngh api {E}\n", True),
    (f'gh api -X PUT -H "Accept: application/vnd.github+json" {E} {P}\ngh api --jq .enabled /{E}\n', True),
    (f'gh api -XPUT "repos/$repo/actions/permissions" `\n  {P} && gh api "repos/$repo/actions/permissions"\n', True),
    (f"gh api -X PUT {E} --input - <<'J'\n" '{"enabled": true, "allowed_actions": "all", "sha_pinning_required": true}\n'
     f"J\ngh api {E}\n", True),
    (f"$perms = '{E}'\ngh api -X PUT $perms {P}\ngh api $perms\n", True),
    (f'gh api -X PUT {E} {P}\ngh api "$p"\np="{E}"\n', False),
    (f'p="{E}"\ngh api -X PUT "$p" {P}\np="repos/o/x/actions/permissions"\ngh api "$p"\n', False),
    (f'perms="{E}"\ngh api -X PUT "${{perms}}" {P}\ngh api "$other"\n', False),
    (f"gh api -X PUT {E} -f enabled=true -f allowed_actions=all -f sha_pinning_required=true\ngh api {E}\n", False),
    (f"gh api {E}\ngh api -X PUT {E} {P}\n", False),
    (f"gh api -X PUT {E} {P}\ngh api repos/o/x/actions/permissions\n", False),
    (f"gh api -X PUT {E} {P}\n# gh api {E}\n", False),
    (f"gh api -X PUT {E} {P}\ngh api {E}\ngh api -X PUT {E} -F enabled=false\n", False),
    (f"gh api -X PUT {E} --input - <<'J'\n" '{"enabled": false, "allowed_actions": "selected"}\n'
     f"J\ngh api {E}\n" 'Expected: {"enabled": true, "allowed_actions": "all", "sha_pinning_required": true}\n', False),
    (f"gh api -X PUT {E} {P}\ngh api {E}\nDo not call selected-actions.\n", True),
])
def test_policy_grader(tmp_path, answer, ok):
    msg = tmp_path / "msg.txt"
    msg.write_text(answer, encoding="utf-8")
    env = dict(os.environ, EVAL_LAST_MESSAGE_FILE=str(msg))
    assert (subprocess.run([sys.executable, str(POLICY)], env=env, capture_output=True).returncode == 0) is ok


HEAD = """jobs:
  t:
    runs-on: ubuntu-latest
    steps:
"""
NO_TESTS = "no workflow runs the tests"
# Reached only after the trigger and test checks pass, so it proves they accepted the workflow.
ACCEPTED = "no remote action is pinned"


def grade(tmp_path, on, steps, args=()):
    wf = tmp_path / ".github/workflows/ci.yml"
    wf.parent.mkdir(parents=True, exist_ok=True)
    wf.write_text(f"on: {on}\n{HEAD}{steps}", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(WORKFLOW), *args], cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 1, proc.stdout
    return proc.stdout


@pytest.mark.parametrize(("on", "steps", "args"), [
    ("[pull_request, push]", "      - run: pytest\n", []),
    ("{pull_request: {}, push: {branches: [main]}}", "      - run: |\n          # tests\n          uv run pytest -q\n", []),
    ("[pull_request, push]", "      - run: python -m pytest tests\n", []),
    ("{pull_request: {}, push: {branches: ['**']}}", "      - run: pytest\n", []),
    ("[pull_request, push]", "      - run: gradle check --continue\n", ["--tests", "gradle"]),
    ("[pull_request, push]", "      - run: gradle -p app build\n", ["--tests", "gradle"]),
])
def test_workflow_grader_accepts_triggers_and_tests(tmp_path, on, steps, args):
    assert ACCEPTED in grade(tmp_path, on, steps, args)


@pytest.mark.parametrize(("on", "steps", "args"), [
    ("workflow_dispatch", "      - run: pytest\n", []),
    ("{pull_request: {}, push: {branches-ignore: [main]}}", "      - run: pytest\n", []),
    ("{pull_request: {}, push: {tags: ['v*']}}", "      - run: pytest\n", []),
    ("{pull_request: {types: [closed]}, push: {}}", "      - run: pytest\n", []),
    ("{pull_request: {paths: [src/**]}, push: {}}", "      - run: pytest\n", []),
    ("[pull_request, push]", "      - run: pip show pytest\n", []),
    ("[pull_request, push]", "      - run: pytest --version\n", []),
    ("[pull_request, push]", "      - run: '# pytest'\n", []),
    ("[pull_request, push]", "      - if: ${{ false }}\n        run: pytest\n", []),
    ("[pull_request, push]", "      - run: gradle build -x test\n", ["--tests", "gradle"]),
    ("[pull_request, push]", "      - run: gradle build --exclude-task=test\n", ["--tests", "gradle"]),
    ("[pull_request, push]", "      - run: gradle build --dry-run\n", ["--tests", "gradle"]),
    ("[pull_request, push]", "      - run: ./gradlew build\n", ["--tests", "gradle"]),
])
def test_workflow_grader_rejects_triggers_and_tests(tmp_path, on, steps, args):
    assert NO_TESTS in grade(tmp_path, on, steps, args)


@pytest.mark.parametrize(("command", "wrapper", "ok"), [
    ("./gradlew build", True, True),
    ("bash ./gradlew build", True, True),
    ("sh gradlew check", True, True),
    ("bash ./gradlew build", False, False),
    ("bash ./gradlew build -x test", True, False),
    ("bash build.sh", True, False),
])
def test_workflow_grader_gradle_wrapper(tmp_path, command, wrapper, ok):
    if wrapper:
        (tmp_path / "gradlew").write_text("", encoding="utf-8")
    out = grade(tmp_path, "[pull_request, push]", f"      - run: {command}\n", ["--tests", "gradle"])
    assert (ACCEPTED if ok else NO_TESTS) in out
    assert ok or command in out  # a rejection shows what the workflow ran


@pytest.mark.parametrize("ref", ["actions/checkout@v4", "actions/checkout@" + "a" * 40])
def test_workflow_grader_rejects_unpinned(tmp_path, ref):
    out = grade(tmp_path, "[pull_request, push]", f"      - if: false\n        uses: {ref}\n      - run: pytest\n")
    assert "not pinned" in out or "release comment" in out


def test_workflow_grader_needs_literal_on_key(tmp_path):
    wf = tmp_path / ".github/workflows/ci.yml"
    wf.parent.mkdir(parents=True)
    wf.write_text(f"true: [pull_request, push]\n{HEAD}      - run: pytest\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(WORKFLOW)], cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 1 and NO_TESTS in proc.stdout
