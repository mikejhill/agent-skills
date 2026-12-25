"""Model-free tests of the java-development new-project graders (runs in CI)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CASE = REPO / "evals" / "skills" / "java-development" / "new-project-outcome"
SCRIPT = REPO / "skills" / "java-development" / "scripts" / "new_project.py"
GRADERS = sorted(path.stem for path in (CASE / "graders").glob("*.md"))
MAIN = "src/main/java/com/acme/logdigest"


def grade(grader: str, workdir: Path) -> bool:
    """Run the script that the grader file names."""
    command = re.search(r'"\{case_dir\}/(.+)" (\w+)', (CASE / "graders" / f"{grader}.md").read_text(encoding="utf-8"))
    assert command
    proc = subprocess.run([sys.executable, str(CASE / command[1]), command[2]], cwd=workdir, capture_output=True, text=True)
    assert "Traceback" not in proc.stderr, proc.stderr
    return proc.returncode == 0


@pytest.fixture
def project(tmp_path: Path) -> Path:
    names = ["--name", "log-digest", "--package", "com.acme.logdigest"]
    subprocess.run([sys.executable, str(SCRIPT), "cli", str(tmp_path), *names], check=True, capture_output=True)
    return tmp_path


@pytest.mark.parametrize("grader", GRADERS)
def test_created_project_passes(grader: str, project: Path) -> None:
    assert grade(grader, project)


@pytest.mark.parametrize("grader", GRADERS)
def test_empty_folder_fails(grader: str, tmp_path: Path) -> None:
    assert not grade(grader, tmp_path)


@pytest.mark.parametrize(
    ("grader", "path", "old", "new"),
    [
        ("compiler", "build.gradle.kts", '"-Werror", ', ""),
        ("compiler", "build.gradle.kts", '"NullAway",', ""),
        ("packages", f"{MAIN}/stats/package-info.java", "@NullMarked", ""),
        ("architecture", "src/test/java/com/acme/logdigest/ArchitectureTest.java", "@ArchTest", "// removed"),
        ("names", "build.gradle.kts", "logdigest.Main", "logdigest.Missing"),
        ("names", "settings.gradle.kts", "log-digest", "word-stats"),
        ("dotfiles", ".gitattributes", "eol=lf", ""),
    ],
)
def test_missing_quality_fails(grader: str, path: str, old: str, new: str, project: Path) -> None:
    text = (project / path).read_text(encoding="utf-8")
    assert old in text
    (project / path).write_text(text.replace(old, new), encoding="utf-8")
    assert not grade(grader, project)
