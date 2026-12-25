"""Tests for new_project.py. They only read and write files; nothing is installed."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "new_project.py"
spec = importlib.util.spec_from_file_location("new_python_project", SCRIPT)
assert spec and spec.loader
new_project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_project)

EXPECTED = {
    ".gitignore", ".python-version", "README.md", "pyproject.toml",
    *(f"src/log_digest/{name}.py" for name in ("__init__", "__main__", "cli", "config", "core", "exceptions", "models")),
    "tests/conftest.py", "tests/test_cli.py", "tests/test_core.py",
}


def files(folder: Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def test_every_file_is_written_under_the_new_name(tmp_path: Path) -> None:
    report = new_project.create(tmp_path, "log-digest")
    assert set(report["written"]) == set(files(tmp_path)) == EXPECTED
    assert report["kept"] == []
    text = b"".join(files(tmp_path).values()).lower()
    assert b"package_name" not in text and b"package-name" not in text and b"\r" not in text
    assert 'log-digest = "log_digest.__main__:Application.main"' in (tmp_path / "pyproject.toml").read_text(encoding="utf-8")


def test_existing_files_are_never_changed(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_bytes(b"[project]\r\n")
    report = new_project.create(tmp_path, "log-digest")
    assert report["kept"] == ["pyproject.toml"]
    assert (tmp_path / "pyproject.toml").read_bytes() == b"[project]\r\n"


def test_second_run_changes_nothing_even_with_crlf(tmp_path: Path) -> None:
    new_project.create(tmp_path, "log-digest")
    settings = tmp_path / "pyproject.toml"
    settings.write_bytes(settings.read_bytes().replace(b"\n", b"\r\n"))
    before = files(tmp_path)
    assert new_project.create(tmp_path, "log-digest") == {"written": [], "kept": []}
    assert files(tmp_path) == before


def test_links_do_not_lead_outside_the_folder(tmp_path: Path) -> None:
    outside, project = tmp_path / "outside", tmp_path / "project"
    outside.mkdir()
    project.mkdir()
    try:
        os.symlink(outside, project / "src", target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot create symbolic links")
    report = new_project.create(project, "log-digest")
    assert list(outside.iterdir()) == []
    assert "src/log_digest/core.py" in report["kept"]


def test_install_without_dotfiles_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assets = tmp_path / "assets"
    shutil.copytree(new_project.ASSETS, assets, ignore=shutil.ignore_patterns(".*"))
    monkeypatch.setattr(new_project, "ASSETS", assets)
    with pytest.raises(ValueError, match="with its dotfiles"):
        new_project.create(tmp_path / "project", "log-digest")
    assert not (tmp_path / "project").exists()


def test_incomplete_install_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assets = tmp_path / "assets"
    shutil.copytree(new_project.ASSETS, assets)
    (assets / "src/package_name/core.py").unlink()
    monkeypatch.setattr(new_project, "ASSETS", assets)
    with pytest.raises(ValueError, match="core.py is missing"):
        new_project.create(tmp_path / "project", "log-digest")
    assert not (tmp_path / "project").exists()


def test_every_template_source_is_listed() -> None:
    sources = {path.relative_to(new_project.ASSETS).as_posix() for path in new_project.ASSETS.rglob("*.py")}
    assert sources <= set(new_project.FILES)


@pytest.mark.parametrize("name", ["build", "htmlcov", "mutants"])
def test_git_tracks_a_package_named_like_build_output(name: str, tmp_path: Path) -> None:
    new_project.create(tmp_path, name)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    command = ["git", "-C", str(tmp_path), "check-ignore", f"src/{name}/core.py", f"{name}/output"]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.stdout.split() == [f"{name}/output"]


def test_every_development_tool_is_reserved() -> None:
    project = (new_project.ASSETS / "pyproject.toml").read_text(encoding="utf-8")
    tools = set(re.findall(r'^    "([a-z-]+)>=', project, re.MULTILINE))
    assert "pytest" in tools
    assert tools <= new_project.RESERVED


def test_tool_output_is_not_copied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assets = tmp_path / "assets"
    shutil.copytree(new_project.ASSETS, assets)
    for output in (".coverage", "uv.lock", ".ruff_cache/data", "src/package_name/__pycache__/core.pyc"):
        (assets / output).parent.mkdir(exist_ok=True)
        (assets / output).write_bytes(b"\x8c")
    monkeypatch.setattr(new_project, "ASSETS", assets)
    assert set(new_project.create(tmp_path / "project", "log-digest")["written"]) == EXPECTED


@pytest.mark.parametrize("name", ["Log-Digest", "log_digest", "1-log", "log--digest", "class", "../log", ""])
def test_invalid_names_write_nothing(name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "project"
    assert new_project.main([str(folder), "--name", name]) == 1
    assert "invalid project name" in capsys.readouterr().err
    assert not folder.exists()


@pytest.mark.parametrize("name", ["time", "logging", "cgi", "tomllib", "poe", "lint-imports", "dist", "nul"])
def test_names_in_use_write_nothing(name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "project"
    assert new_project.main([str(folder), "--name", name]) == 1
    assert "choose another name" in capsys.readouterr().err
    assert not folder.exists()


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert new_project.main([str(tmp_path / "né w"), "--name", "demo"]) == 0
    assert "src/demo/core.py" in json.loads(capsys.readouterr().out)["written"]
