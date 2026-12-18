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


@pytest.mark.parametrize(("on", "steps", "args"), [
    ("[pull_request, push]", "      - run: pytest\n", []),  # nothing pinned
    ("[pull_request, push]", "      - uses: actions/checkout@v4\n      - run: pytest\n", []),
    ("[pull_request, push]", "      - uses: actions/checkout@" + "a" * 40 + "\n      - run: pytest\n", []),
    ("workflow_dispatch", "      - run: pytest\n", []),
    ("{pull_request: {}, push: {branches-ignore: [main]}}", "      - run: pytest\n", []),
    ("{pull_request: {}, push: {tags: ['v*']}}", "      - run: pytest\n", []),
    ("{pull_request: {types: [closed]}, push: {}}", "      - run: pytest\n", []),
    ("[pull_request, push]", "      - run: pip show pytest\n", []),
    ("[pull_request, push]", "      - run: pytest --version\n", []),
    ("[pull_request, push]", "      - if: ${{ false }}\n        run: pytest\n", []),
    ("[pull_request, push]", "      - run: gradle build -x test\n", ["--tests", "gradle"]),
    ("[pull_request, push]", "      - run: gradle build --exclude-task=test\n", ["--tests", "gradle"]),
    ("[pull_request, push]", "      - run: ./gradlew build\n", ["--tests", "gradle"]),
])
def test_workflow_grader_rejects(tmp_path, on, steps, args):
    wf = tmp_path / ".github/workflows/ci.yml"
    wf.parent.mkdir(parents=True)
    wf.write_text(f"on: {on}\n{HEAD}{steps}", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(WORKFLOW), *args], cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 1, proc.stdout
