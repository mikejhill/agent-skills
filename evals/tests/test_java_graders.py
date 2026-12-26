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
        ("compiler", "build.gradle.kts", "NullAway:OnlyNullMarked", "NullAway:Other"),
        ("compiler", "build.gradle.kts", "NullAway:JSpecifyMode", "NullAway:Other"),
        ("sample", "build.gradle.kts", "useJUnitPlatform()", ""),
        ("sample", f"{MAIN}/Main.java", "package com.acme.logdigest;", "package com.acme.other;"),
        ("sample", f"{MAIN}/Main.java", "void main(", "void start("),
        ("sample", f"{MAIN}/Main.java", "public static void main(", "private static void main("),
        ("packages", f"{MAIN}/stats/package-info.java", "@NullMarked", ""),
        ("architecture", "src/test/java/com/acme/logdigest/ArchitectureTest.java", "@ArchTest", "// removed"),
        ("architecture", "src/test/java/com/acme/logdigest/ArchitectureTest.java", '"com.acme.logdigest"', '"com.acme.other"'),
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


@pytest.mark.parametrize("removed", [f"{MAIN}/cli", "src/test/java/com/acme/logdigest"])
def test_missing_sample_or_behavior_tests_fail(removed: str, project: Path) -> None:
    for path in (project / removed).rglob("*.java"):
        if path.name != "ArchitectureTest.java":
            path.unlink()
    assert not grade("sample", project)


def test_equivalent_forms_pass(project: Path) -> None:
    package = project / MAIN / "stats" / "package-info.java"
    text = package.read_text(encoding="utf-8").replace("@NullMarked", "@org.jspecify.annotations.NullMarked")
    package.write_text(text.replace("import org.jspecify.annotations.NullMarked;", ""), encoding="utf-8")
    (project / "src/test/java/com/acme/logdigest/ArchitectureTest.java").write_text(
        """package com.acme.logdigest;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

class ArchitectureTest {
  @Test
  void layers() {
    slices().matching("com.acme.logdigest.(*)..").should().beFreeOfCycles()
        .check(new ClassFileImporter().importPackages("com.acme.logdigest"));
  }
}
""",
        encoding="utf-8",
    )
    assert grade("packages", project)
    assert grade("architecture", project)


def test_a_scan_that_checks_nothing_fails(project: Path) -> None:
    test = project / "src/test/java/com/acme/logdigest/ArchitectureTest.java"
    test.write_text(
        "package com.acme.logdigest;\nimport com.tngtech.archunit.core.importer.ClassFileImporter;\n"
        'class ArchitectureTest { @Test void scan() { new ClassFileImporter().importPackages("com.acme.logdigest"); } }\n',
        encoding="utf-8",
    )
    assert not grade("architecture", project)


def test_globs_in_strings_are_not_comments(project: Path) -> None:
    build = project / "build.gradle.kts"
    text = build.read_text(encoding="utf-8")
    build.write_text(text.replace("\ngroup =", '\ntasks.jar { exclude("internal/**") }\ngroup =', 1), encoding="utf-8")
    assert "internal/**" in build.read_text(encoding="utf-8")
    assert all(grade(grader, project) for grader in GRADERS)


@pytest.mark.parametrize(
    ("packages", "passes"), [("org.other,com.acme.logdigest", True), ("com.acme.other", False), ("com.acme.logdigest2", False)]
)
def test_annotated_packages_must_cover_the_application(packages: str, passes: bool, project: Path) -> None:
    build = project / "build.gradle.kts"
    old = '"NullAway:OnlyNullMarked", "true"'
    text = build.read_text(encoding="utf-8")
    assert old in text
    build.write_text(text.replace(old, f'"NullAway:AnnotatedPackages", "{packages}"'), encoding="utf-8")
    assert grade("compiler", project) is passes


@pytest.mark.parametrize("scan", ["packagesOf = Main.class,", ""])
def test_default_and_class_based_scans_pass(scan: str, project: Path) -> None:
    test = project / "src/test/java/com/acme/logdigest/ArchitectureTest.java"
    text = test.read_text(encoding="utf-8")
    assert "packages = ArchitectureTest.ROOT," in text
    test.write_text(text.replace("packages = ArchitectureTest.ROOT,", scan), encoding="utf-8")
    assert grade("architecture", project)
