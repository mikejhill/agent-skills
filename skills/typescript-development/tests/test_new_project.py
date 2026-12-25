"""Tests for new_project.py. They only read and write files; no package is installed."""

import importlib.util
import json
import shutil
import os
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "new_project.py"
spec = importlib.util.spec_from_file_location("new_project", SCRIPT)
assert spec and spec.loader
new_project = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_project)

GATES = ["format:check", "lint", "typecheck", "boundaries", "unused", "test", "build"]
# Per target: samples present, samples absent, verify steps, manifest fields, fields absent
EXPECTED = {
    "cli": (["src/main.ts", "tests/e2e/cli.test.ts"], ["src/index.ts"], ["check", "test:e2e", "package:check"], ["bin"], ["exports", "types"]),
    "library": (["src/index.ts"], ["src/main.ts", "src/cli", "tests/cli", "tests/e2e"], ["check", "package:check"], ["exports", "types"], ["bin"]),
    "cli-library": (["src/main.ts", "src/index.ts"], [], ["check", "test:e2e", "package:check"], ["bin", "exports", "types"], []),
    "service": (["src/main.ts", ".env.example"], ["src/index.ts"], ["check", "test:e2e"], ["dependencies"], ["bin", "exports"]),
    "browser": (["src/main.ts", "index.html", "tsconfig.app.json"], ["tsconfig.build.json"], ["check", "test:e2e"], [], ["bin", "exports"]),
}
CONFIG = [
    ".gitignore", ".gitattributes", ".editorconfig", ".prettierignore", ".dependency-cruiser.mjs",
    "eslint.config.mjs", "tsconfig.json", "vitest.config.ts", "tests/setup.ts",
]


def package(folder: Path) -> dict:
    return json.loads((folder / "package.json").read_text(encoding="utf-8"))


def steps(manifest: dict, script: str) -> list[str]:
    return [step.removeprefix("pnpm run ") for step in manifest["scripts"][script].split(" && ")]


def test_all_targets_are_covered() -> None:
    assert set(new_project.FOLDERS) == {*EXPECTED, "scripts"}


@pytest.mark.parametrize("target", EXPECTED)
def test_full_project(target: str, tmp_path: Path) -> None:
    present, absent, verify, fields, no_fields = EXPECTED[target]
    report = new_project.create(target, tmp_path, "demo", False)
    assert report["kept"] == [] and report["package_json"] is None
    assert [path for path in CONFIG + present if not (tmp_path / path).is_file()] == []
    assert [path for path in absent if (tmp_path / path).exists()] == []
    manifest = package(tmp_path)
    assert manifest["name"] == "demo"
    assert steps(manifest, "check") == GATES and steps(manifest, "verify") == verify
    assert set(fields) <= set(manifest) and not set(no_fields) & set(manifest)


@pytest.mark.parametrize("target", new_project.FOLDERS)
def test_install_without_dotfiles_fails(target: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assets = tmp_path / "assets"
    shutil.copytree(new_project.ASSETS, assets, ignore=shutil.ignore_patterns(".*"))
    monkeypatch.setattr(new_project, "ASSETS", assets)
    with pytest.raises(ValueError, match="with its dotfiles"):
        new_project.create(target, tmp_path / "project", None, False)
    assert not (tmp_path / "project").exists()


@pytest.mark.parametrize("target", EXPECTED)
def test_config_only(target: str, tmp_path: Path) -> None:
    new_project.create(target, tmp_path, None, True)
    assert not (tmp_path / "src").exists() and not (tmp_path / "scripts").exists()
    assert [path.name for path in (tmp_path / "tests").iterdir()] == ["setup.ts"]
    manifest = package(tmp_path)
    assert steps(manifest, "check") == GATES
    assert "test:e2e" not in manifest["scripts"] and "test:e2e" not in manifest["scripts"]["verify"]
    assert not {"fast-check", "autocannon", "@axe-core/playwright"} & set(manifest["devDependencies"])


def test_scripts_target_has_no_build_or_tests(tmp_path: Path) -> None:
    new_project.create("scripts", tmp_path, "chores", False)
    assert not any((tmp_path / name).exists() for name in ("src", "tests", "vitest.config.ts", "tsconfig.build.json"))
    manifest = package(tmp_path)
    assert manifest["private"] is True and steps(manifest, "check") == ["format:check", "lint", "typecheck", "unused"]
    assert "src/" not in (tmp_path / "knip.json").read_text(encoding="utf-8")


def test_target_edits(tmp_path: Path) -> None:
    for target in ("library", "cli", "browser"):
        new_project.create(target, tmp_path / target, None, False)

    def text(path: str) -> str:
        return (tmp_path / path).read_text(encoding="utf-8")

    assert "UsageError" not in text("library/src/index.ts") + text("library/src/shared/errors.ts")
    assert "src/index.ts" not in text("cli/knip.json") and "attw" not in text("cli/package.json")
    assert "tsconfig.app.json" in text("browser/.dependency-cruiser.mjs")
    assert 'playwright.configs["flat/recommended"]' in text("browser/eslint.config.mjs")


def test_command_name_reaches_usage_text_and_tests(tmp_path: Path) -> None:
    new_project.create("cli", tmp_path, "@acme/csv-to-json", False)
    assert package(tmp_path)["name"] == "@acme/csv-to-json"
    assert package(tmp_path)["bin"] == {"csv-to-json": "./dist/main.js"}
    assert "Usage: csv-to-json" in (tmp_path / "src/cli/command-line.ts").read_text(encoding="utf-8")
    assert not [p for p in tmp_path.rglob("*") if p.is_file() and "word-stats" in p.read_text(encoding="utf-8")]


def test_existing_files_are_never_changed(tmp_path: Path) -> None:
    original = b'\xef\xbb\xbf{"name": "mine",\r\n "scripts": {"test": "mine"}}'
    (tmp_path / "package.json").write_bytes(original)
    (tmp_path / "tsconfig.json").write_bytes(b"{}\n")
    report = new_project.create("library", tmp_path, "other", True)
    assert sorted(report["kept"]) == ["package.json", "tsconfig.json"]
    assert (tmp_path / "package.json").read_bytes() == original
    assert (tmp_path / "tsconfig.json").read_bytes() == b"{}\n"
    assert steps(report["package_json"], "check") == GATES


def test_second_run_changes_nothing_even_with_crlf(tmp_path: Path) -> None:
    new_project.create("service", tmp_path, None, False)
    settings = tmp_path / "tsconfig.json"
    settings.write_bytes(settings.read_bytes().replace(b"\n", b"\r\n"))
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    assert new_project.create("service", tmp_path, None, False) == {"written": [], "kept": [], "package_json": None}
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before


def test_links_do_not_lead_outside_the_folder(tmp_path: Path) -> None:
    outside, project = tmp_path / "outside", tmp_path / "project"
    outside.mkdir()
    project.mkdir()
    try:
        os.symlink(outside, project / "src", target_is_directory=True)
        os.symlink(outside / "package.json", project / "package.json")
    except OSError:
        pytest.skip("this account cannot create symbolic links")
    report = new_project.create("cli", project, None, False)
    assert list(outside.iterdir()) == []
    assert "package.json" in report["kept"] and "src/main.ts" in report["kept"]


def test_command_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "né w"
    assert new_project.main(["cli", str(folder), "--name", "demo"]) == 0
    assert "package.json" in json.loads(capsys.readouterr().out)["written"]
    assert not [path for path in folder.rglob("*") if path.is_file() and b"\r" in path.read_bytes()]
    assert new_project.main(["cli", str(tmp_path / "bad"), "--name", "Not Valid"]) == 1
    assert "invalid package name" in capsys.readouterr().err
    assert not (tmp_path / "bad").exists()
