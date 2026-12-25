"""Model-free tests of the python-development new-project graders (runs in CI)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CHECK = REPO / "evals" / "skills" / "python-development" / "new-project-outcome" / "check.py"
SCRIPT = REPO / "skills" / "python-development" / "scripts" / "new_project.py"
CHECKS = ["strict", "gates", "layout", "classes", "dotfiles"]

pytestmark = pytest.mark.skipif(sys.version_info < (3, 11), reason="the grader needs tomllib")


def grade(check: str, workdir: Path) -> bool:
    proc = subprocess.run([sys.executable, str(CHECK), check], cwd=workdir, capture_output=True, text=True)
    assert "Traceback" not in proc.stderr, proc.stderr
    return proc.returncode == 0


@pytest.fixture
def project(tmp_path: Path) -> Path:
    subprocess.run([sys.executable, str(SCRIPT), str(tmp_path), "--name", "log-digest"], check=True, capture_output=True)
    return tmp_path


@pytest.mark.parametrize("check", CHECKS)
def test_created_project_passes(check: str, project: Path) -> None:
    assert grade(check, project)


@pytest.mark.parametrize("check", CHECKS)
def test_empty_folder_fails(check: str, tmp_path: Path) -> None:
    assert not grade(check, tmp_path)


@pytest.mark.parametrize(
    ("check", "path", "old", "new"),
    [
        ("strict", "pyproject.toml", 'all = "error"', 'all = "warn"'),
        ("strict", "pyproject.toml", '    "ANN",', '    # "ANN",'),
        ("gates", "pyproject.toml", '"typecheck", "boundaries", ', '"typecheck", '),
        ("gates", "pyproject.toml", "fail_under = 90", "fail_under = 50"),
        ("gates", "pyproject.toml", '"ruff check ."', '"ruff check . --fix"'),
        ("strict", "pyproject.toml", '    "D107",', '    "D",'),
        ("gates", "pyproject.toml", '["format-check", "lint"', '["format", "format-check", "lint"'),
        ("gates", "pyproject.toml", '"pytest --cov"', '"pytest --cov-fail-under=90"'),
        ("gates", "pyproject.toml", '    "poethepoet>=0.48",\n', ""),
        ("gates", "pyproject.toml", "[dependency-groups]", "[unused]"),
        ("layout", "pyproject.toml", "log_digest.__main__", "log_digest.missing"),
        ("gates", "pyproject.toml", 'help = "Run every quality gate"', 'deps = ["fix"], help = "Run every quality gate"'),
        ("gates", "pyproject.toml", "[tool.ruff]", "[tool.ruff]\nfix = true"),
        ("gates", "pyproject.toml", "--cov", "--cov --no-cov"),
        ("layout", "pyproject.toml", "[build-system]", "[tool.other]"),
        ("layout", "pyproject.toml", "Application.main", "Application.missing"),
        ("layout", "pyproject.toml", "Application.main", "Application.run"),
        ("layout", "README.md", "# log-digest", "# package-name"),
        ("classes", "src/log_digest/core.py", "class Processor:", "def run() -> None: ...\n\n\nclass Processor:"),
        ("dotfiles", ".gitignore", ".venv/", ""),
    ],
)
def test_missing_quality_fails(check: str, path: str, old: str, new: str, project: Path) -> None:
    text = (project / path).read_text(encoding="utf-8")
    assert old in text
    (project / path).write_text(text.replace(old, new, 1), encoding="utf-8")
    assert not grade(check, project)
