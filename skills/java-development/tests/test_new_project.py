"""Tests for new_project.py. They only read and write files; no Gradle build runs."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "new_project.py"
spec = importlib.util.spec_from_file_location("new_java_project", SCRIPT)
assert spec and spec.loader
new_project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_project)

PACKAGE = "org.acme.logdigest"
CONFIG = {
    "build.gradle.kts", "settings.gradle.kts", "gradle.properties", "gradle/libs.versions.toml",
    "config/checkstyle/checkstyle.xml", "src/test/resources/junit-platform.properties",
    ".gitignore", ".gitattributes", ".editorconfig",
}


def files(folder: Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def create(target: str, folder: Path, config_only: bool = False) -> dict[str, list[str]]:
    return new_project.create(target, folder, "log-digest", PACKAGE, config_only)


@pytest.mark.parametrize("target", new_project.TARGETS)
def test_every_file_is_written_under_the_new_names(target: str, tmp_path: Path) -> None:
    report = create(target, tmp_path)
    written = files(tmp_path)
    assert set(report["written"]) == set(written) and report["kept"] == [] and CONFIG <= set(written)
    text = b"".join(written.values())
    assert not re.search(rb"wordstats|word-stats|com[./]example|\r", text)
    for path, content in written.items():
        if path.endswith(".java"):
            package = re.search(rb"^package ([\w.]+);", content, re.M)
            assert package and Path(path).parent.as_posix().endswith(package[1].decode().replace(".", "/"))


@pytest.mark.parametrize("target", new_project.TARGETS)
def test_every_package_has_a_null_marked_package_file(target: str, tmp_path: Path) -> None:
    create(target, tmp_path)
    folders = {path.parent for path in tmp_path.rglob("*.java")}
    assert [f for f in folders if "@NullMarked" not in (f / "package-info.java").read_text(encoding="utf-8")] == []


def test_targets_differ_in_the_command_line(tmp_path: Path) -> None:
    for target in new_project.TARGETS:
        create(target, tmp_path / target)
    root = "src/main/java/org/acme/logdigest"
    build = {t: (tmp_path / t / "build.gradle.kts").read_text(encoding="utf-8") for t in new_project.TARGETS}
    assert (tmp_path / "cli" / root / "Main.java").is_file() and not (tmp_path / "library" / root / "Main.java").exists()
    assert not (tmp_path / "library" / root / "cli").exists()
    assert 'mainClass = "org.acme.logdigest.Main"' in build["cli"] and 'group = "org.acme"' in build["cli"]
    assert "`java-library`" in build["library"] and not re.search("application|picocli|[.]Main|Exclusions", build["library"])


def test_config_only_leaves_out_the_sample(tmp_path: Path) -> None:
    create("library", tmp_path, config_only=True)
    tests = "src/test/java/org/acme/logdigest"
    assert set(files(tmp_path)) == CONFIG | {f"{tests}/ArchitectureTest.java", f"{tests}/package-info.java"}


def test_existing_files_are_never_changed(tmp_path: Path) -> None:
    (tmp_path / "build.gradle.kts").write_bytes(b"plugins {}\r\n")
    assert create("cli", tmp_path)["kept"] == ["build.gradle.kts"]
    assert (tmp_path / "build.gradle.kts").read_bytes() == b"plugins {}\r\n"


def test_second_run_changes_nothing_even_with_crlf(tmp_path: Path) -> None:
    create("cli", tmp_path)
    build = tmp_path / "build.gradle.kts"
    build.write_bytes(build.read_bytes().replace(b"\n", b"\r\n"))
    before = files(tmp_path)
    assert create("cli", tmp_path) == {"written": [], "kept": []}
    assert files(tmp_path) == before


def test_links_do_not_lead_outside_the_folder(tmp_path: Path) -> None:
    outside, project = tmp_path / "outside", tmp_path / "project"
    outside.mkdir()
    project.mkdir()
    try:
        os.symlink(outside, project / "src", target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot create symbolic links")
    report = create("cli", project)
    assert list(outside.iterdir()) == []
    assert "src/main/java/org/acme/logdigest/Main.java" in report["kept"]


def test_a_linked_file_outside_is_reported_even_when_identical(tmp_path: Path) -> None:
    create("cli", tmp_path / "original")
    project = tmp_path / "project"
    project.mkdir()
    try:
        (project / "build.gradle.kts").symlink_to(tmp_path / "original" / "build.gradle.kts")
    except OSError:
        pytest.skip("links need extra rights on this system")
    assert create("cli", project)["kept"] == ["build.gradle.kts"]


@pytest.mark.parametrize(("path", "message"), [("build.gradle", "build.gradle.kts"), ("settings.gradle", "instead of"), ("gradle", "not a folder")])
def test_conflicts_write_nothing(path: str, message: str, tmp_path: Path) -> None:
    (tmp_path / path).write_text("// existing\n", encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        create("library", tmp_path)
    assert [entry.name for entry in tmp_path.iterdir()] == [path]


def test_a_folder_in_place_of_a_file_writes_nothing(tmp_path: Path) -> None:
    (tmp_path / "settings.gradle.kts").mkdir()
    with pytest.raises(ValueError, match="is a folder"):
        create("cli", tmp_path)
    assert len(list(tmp_path.iterdir())) == 1


def test_a_linked_folder_with_other_content_is_kept(tmp_path: Path) -> None:
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "test").write_text("a file", encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    try:
        (project / "src").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    except OSError:
        pytest.skip("links need extra rights on this system")
    report = create("cli", project)
    assert report["kept"] and all(path.startswith("src/") for path in report["kept"])
    assert [entry.name for entry in (tmp_path / "elsewhere").iterdir()] == ["test"]


def test_install_without_dotfiles_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assets = tmp_path / "assets"
    shutil.copytree(new_project.ASSETS, assets, ignore=shutil.ignore_patterns(".*"))
    monkeypatch.setattr(new_project, "ASSETS", assets)
    with pytest.raises(ValueError, match="with its dotfiles"):
        create("cli", tmp_path / "project")
    assert not (tmp_path / "project").exists()


def test_incomplete_install_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assets = tmp_path / "assets"
    shutil.copytree(new_project.ASSETS, assets)
    (assets / new_project.MAIN / "stats/TextStats.java").unlink()
    monkeypatch.setattr(new_project, "ASSETS", assets)
    with pytest.raises(ValueError, match="TextStats.java is missing"):
        create("cli", tmp_path / "project")
    assert not (tmp_path / "project").exists()


def test_every_template_source_is_listed() -> None:
    sources = {path.relative_to(new_project.ASSETS).as_posix() for path in new_project.ASSETS.rglob("*.java")}
    assert sources <= set(new_project.FILES) and len(new_project.FILES) == len(set(new_project.FILES))


def test_git_tracks_a_package_named_build(tmp_path: Path) -> None:
    new_project.create("cli", tmp_path, "build", "org.acme.build", False)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    paths = ["src/main/java/org/acme/build/Main.java", "build/classes", "stats/build/classes"]
    result = subprocess.run(["git", "-C", str(tmp_path), "check-ignore", *paths], capture_output=True, text=True)
    assert result.stdout.split() == ["build/classes", "stats/build/classes"]


def test_tool_output_is_not_copied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assets = tmp_path / "assets"
    shutil.copytree(new_project.ASSETS, assets)
    for output in ("gradle.lockfile", ".gradle/data", "build/Main.class", "src/main/Main.class"):
        (assets / output).parent.mkdir(exist_ok=True)
        (assets / output).write_bytes(b"\x8c")
    create("cli", tmp_path / "expected")
    monkeypatch.setattr(new_project, "ASSETS", assets)
    create("cli", tmp_path / "project")
    assert files(tmp_path / "project") == files(tmp_path / "expected")


@pytest.mark.parametrize(
    ("name", "package"),
    [
        ("Log-Digest", PACKAGE),
        ("../log", PACKAGE),
        ("log-digest", "logdigest"),
        ("log-digest", "org.acme.log-digest"),
        ("log-digest", "org.acme.new"),
        ("log-digest", "org.acme.nul"),
        ("nul", PACKAGE),
        ("com1", PACKAGE),
        ("log-digest", "javax.crypto"),
        ("log-digest", "org.w3c.dom"),
        ("log-digest", "netscape.javascript"),
        ("log-digest", "java.logdigest"),
        ("log-digest", "org..logdigest"),
    ],
)
def test_invalid_names_write_nothing(name: str, package: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "project"
    assert new_project.main(["cli", str(folder), "--name", name, "--package", package]) == 1
    assert "invalid" in capsys.readouterr().err
    assert not folder.exists()


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "né w"
    assert new_project.main(["library", str(folder), "--name", "demo", "--package", "com.example.demo"]) == 0
    assert "src/main/java/com/example/demo/stats/TextStats.java" in json.loads(capsys.readouterr().out)["written"]
