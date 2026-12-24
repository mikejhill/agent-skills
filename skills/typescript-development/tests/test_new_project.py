"""Tests for new_project.py. They only read and write files; no package is installed."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "new_project.py"
spec = importlib.util.spec_from_file_location("new_project", SCRIPT)
assert spec and spec.loader
new_project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_project)


def package(folder: Path) -> dict:
    return json.loads((folder / "package.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("config_only", [False, True])
@pytest.mark.parametrize("target", sorted(new_project.FOLDERS))
def test_every_target_is_consistent(target: str, config_only: bool, tmp_path: Path) -> None:
    report = new_project.create(target, tmp_path, "demo", config_only)
    assert report["kept"] == [] and report["package_json"]["state"] == "created"
    assert not list(tmp_path.rglob("dot-*"))
    assert (tmp_path / ".gitignore").is_file() and (tmp_path / "tests/setup.ts").is_file()
    assert (tmp_path / "src").exists() is not config_only
    manifest = package(tmp_path)
    assert manifest["name"] == "demo"
    for step in manifest["scripts"]["verify"].split(" && "):
        assert step.removeprefix("pnpm run ") in manifest["scripts"]
    for script, need in new_project.SCRIPT_NEEDS.items():
        assert script not in manifest["scripts"] or (tmp_path / need).exists()
    assert ("exports" in manifest) == (tmp_path / "src/index.ts").exists()
    assert ("attw" in manifest["scripts"].get("package:check", "")) == ("exports" in manifest)
    assert "knip" in manifest["scripts"]["check"] or "unused" in manifest["scripts"]["check"]


def test_targets_leave_out_what_they_do_not_need(tmp_path: Path) -> None:
    new_project.create("library", tmp_path / "library", None, False)
    new_project.create("cli", tmp_path / "cli", None, False)
    new_project.create("browser", tmp_path / "browser", None, False)
    assert not (tmp_path / "library/src/cli").exists() and "bin" not in package(tmp_path / "library")
    assert "UsageError" not in (tmp_path / "library/src/index.ts").read_text(encoding="utf-8")
    assert "src/index.ts" not in (tmp_path / "cli/knip.json").read_text(encoding="utf-8")
    assert "tsconfig.app.json" in (tmp_path / "browser/.dependency-cruiser.mjs").read_text(encoding="utf-8")
    assert "eslint-plugin-playwright" in (tmp_path / "browser/eslint.config.mjs").read_text(encoding="utf-8")


EXISTING = {"name": "mine", "packageManager": "pnpm@12.0.0", "scripts": {"test": "mine"}}


def test_existing_files_and_values_win(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src/index.ts").write_text("export {};\n", encoding="utf-8")
    (tmp_path / "tsconfig.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "package.json").write_text(json.dumps(EXISTING), encoding="utf-8")
    report = new_project.create("library", tmp_path, "ignored", True)
    assert report["kept"] == ["tsconfig.json"]
    assert (tmp_path / "tsconfig.json").read_text(encoding="utf-8") == "{}\n"
    assert report["package_json"] == {"state": "merged", "kept_values": ["packageManager", "scripts.test"]}
    manifest = package(tmp_path)
    assert manifest["name"] == "mine" and "description" not in manifest
    assert manifest["scripts"]["test"] == "mine" and "check" in manifest["scripts"]
    assert "exports" in manifest and "devEngines" not in manifest


def test_second_run_changes_nothing(tmp_path: Path) -> None:
    new_project.create("service", tmp_path, None, False)
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    report = new_project.create("service", tmp_path, None, False)
    assert report == {"written": [], "kept": [], "package_json": {"state": "unchanged", "kept_values": []}}
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before


def test_invalid_manifest_stops_before_writing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "package.json").write_text("{", encoding="utf-8")
    assert new_project.main(["cli", str(tmp_path)]) == 1
    assert "error:" in capsys.readouterr().err
    assert [path.name for path in tmp_path.iterdir()] == ["package.json"]
