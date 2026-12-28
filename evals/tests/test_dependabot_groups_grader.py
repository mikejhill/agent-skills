"""The Dependabot groups grader rejects a group that can take a major update."""

import subprocess
import sys
from pathlib import Path

import pytest

GRADER = Path(__file__).parents[1] / "skills/github-actions/dependabot-auto-merge/check_groups.py"
LIMITED = "{patterns: ['*'], update-types: [minor, patch]}"


@pytest.mark.parametrize(("groups", "passes"), [
    (f"{{all: {LIMITED}}}", True),
    (f"{{all: {LIMITED}, sec: {{applies-to: security-updates, patterns: ['*']}}}}", True),
    (f"{{all: {LIMITED}, dev: {{patterns: ['*']}}}}", False),
    ("{all: {patterns: ['*'], update-types: [major, minor, patch]}}", False),
    ("{}", False),
])
def test_every_group_excludes_majors(tmp_path, groups, passes):
    pytest.importorskip("yaml")
    config = tmp_path / ".github/dependabot.yml"
    config.parent.mkdir()
    config.write_text(f"version: 2\nupdates:\n  - package-ecosystem: pip\n    groups: {groups}\n", encoding="utf-8")
    run = subprocess.run([sys.executable, str(GRADER)], cwd=tmp_path, capture_output=True)
    assert (run.returncode == 0) is passes
