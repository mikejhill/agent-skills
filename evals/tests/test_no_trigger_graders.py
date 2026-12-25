"""The result graders that replace the load check under Codex."""

import subprocess
import sys
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
DOCKERIGNORE = SKILLS / "gitignore-standards" / "dockerignore" / "check.py"
NO_HANDOFF = SKILLS / "handoff" / "pause-same-chat" / "no_handoff.py"


def passes(script, cwd):
    return subprocess.run([sys.executable, str(script)], cwd=cwd, capture_output=True, check=False).returncode == 0


@pytest.mark.parametrize("text, ok", [
    ("# Dependencies\n**/node_modules\n.git\n", True),
    ("node_modules/\n### Logs\n*.log\n", True),
    ("### Base Template\n.env\n\n### Node Template\nnode_modules/\n", False),
    ("node_modules\n\n### Project-Specific Rules\ndist\n", False),
    ("*\n!package.json\n!*.js\n", True),
    ("**/node_modules/**\n", True),
    ("/node_modules/\n", True),
    ("node_modules\n!node_modules\n", False),
    ("*\n!package.json\n!node_modules\n", False),
    ("node_modules\npackage.json\n", False),
    (".git\n", False),
    (None, False),
])
def test_dockerignore(tmp_path, text, ok):
    if text is not None:
        (tmp_path / ".dockerignore").write_text(text, encoding="utf-8")
    assert passes(DOCKERIGNORE, tmp_path) is ok


@pytest.mark.parametrize("path, text, ok", [
    (None, "", True),
    ("work/.agents/skills/handoff/SKILL.md", "# Handoff\n", True),
    ("work/STATUS.md", "# Weekly status\n", True),
    ("tmp/agent-skills/handoff/handoff-20261225-010203-fix.md", "x", False),
    ("work/HANDOFF.md", "x", False),
    ("work/notes.md", "# Handoff: fix Safari export\n", False),
])
def test_no_handoff(tmp_path, path, text, ok):
    for folder in ("work", "tmp"):
        (tmp_path / folder).mkdir()
    if path:
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    assert passes(NO_HANDOFF, tmp_path / "work") is ok
