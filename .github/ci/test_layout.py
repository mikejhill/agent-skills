"""Checks for the harness-folder convention (README: Harness-specific items).

Items for one harness live under harnesses/<harness>/<kind>/. This file checks
the library's own rules:

- each kind folder is one of those in AGENTS.md and holds only files with that
  kind's pattern;
- an item name may not also exist at the root, or one destination would get
  two different items with the same name;
- the README's example configuration names every harness folder.

What SkillSinc accepts is SkillSinc's to say, so a pinned release plans each
harness folder for its harness, and any item it refuses or skips fails.

It also checks that every instruction file is always-on (applyTo "**").
"""

from __future__ import annotations

import json
import os
import re
import site
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
HARNESSES = REPO / "harnesses"
# File pattern per kind (AGENTS.md: Placement); skills are folders with a SKILL.md.
SUFFIX = {
    "instructions": ".instructions.md",
    "agents": ".agent.md",
    "prompts": ".prompt.md",
    "hooks": ".json",
    "mcp": ".json",
    "resources": ".md",
}
KINDS = {"skills", *SUFFIX}
# AGENTS.md: names are lowercase and hyphen-separated.
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def item_name(kind: str, path: Path) -> str | None:
    """The entry's item name, or None if it does not follow the kind's file pattern."""
    if path.name.startswith(".") or path.name.endswith(".intent.md") or path.name == "INTENT.md":
        return None
    if kind == "skills":
        return path.name if path.is_dir() and (path / "SKILL.md").is_file() else None
    suffix = SUFFIX[kind]
    if path.is_file() and path.name.endswith(suffix) and len(path.name) > len(suffix):
        return path.name[: -len(suffix)]
    return None


def bad_names(kind_dir: Path) -> list[str]:
    names = (item_name(kind_dir.name, p) for p in kind_dir.iterdir())
    return sorted(n for n in names if n and not NAME.fullmatch(n))


def stray(kind_dir: Path) -> list[str]:
    """Entries in a kind folder that are neither items nor intent sidecars."""
    out = []
    for p in kind_dir.iterdir():
        if p.name.startswith("."):
            continue
        if item_name(kind_dir.name, p) is None and not p.name.endswith(".intent.md"):
            out.append(p.relative_to(REPO).as_posix())
    return out


def items(kind_dir: Path) -> set[str]:
    if not kind_dir.is_dir():
        return set()
    names = (item_name(kind_dir.name, p) for p in kind_dir.iterdir())
    return {n for n in names if n}


def harness_dirs() -> list[Path]:
    if not HARNESSES.is_dir():
        return []
    return sorted(p for p in HARNESSES.iterdir() if not p.name.startswith("."))


def test_harness_folders_hold_items_only() -> None:
    for d in harness_dirs():
        assert d.is_dir(), f"{d.relative_to(REPO)}: expected a folder"
        children = [p for p in d.iterdir() if not p.name.startswith(".")]
        assert children, f"harnesses/{d.name} is empty; remove it and its README source"
        for child in children:
            rel = child.relative_to(REPO).as_posix()
            assert child.is_dir() and child.name in KINDS, f"{rel}: only kind folders {sorted(KINDS)} belong here"
            assert items(child), f"{rel} holds no item"
            assert not stray(child), f"{rel}: not items: {stray(child)}"
            assert not bad_names(child), f"{rel}: names must be lowercase and hyphen-separated: {bad_names(child)}"


def refused_items(source: Path, harness: str, tmp: Path) -> list[str]:
    """What SkillSinc reports against delivering source to harness; writes only below tmp."""
    config = tmp / "config.json"
    config.write_text(
        json.dumps(
            {
                "version": 1,
                "sources": {"library": {"path": str(source)}},
                "destinations": {harness: {"path": str(tmp / "out")}},
                "routes": [{"sources": ["library"], "destinations": [harness], "allow_lossy": True}],
            }
        ),
        encoding="utf-8",
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("SKILLSINC_")}
    env |= {"HOME": str(tmp), "USERPROFILE": str(tmp), "XDG_STATE_HOME": str(tmp / "state")}
    # A new HOME would also hide packages installed with pip install --user.
    env["PYTHONUSERBASE"] = site.getuserbase()
    run = subprocess.run(
        [sys.executable, "-m", "skillsinc", "plan", "--json", "--config", str(config)],
        capture_output=True,
        encoding="utf-8",
        env=env,
        timeout=60,
    )
    if not run.stdout.strip():
        return [run.stderr.strip() or f"skillsinc exited with {run.returncode}"]
    report = json.loads(run.stdout)
    problems = [f"{name}: {error}" for name, error in report["source_errors"].items()]
    for destination in report["destinations"]:
        problems += map(str, destination["errors"])
        problems += [f"{s['item']}: {s['reason']}" for s in destination["skipped"]]
        if not destination["changes"]:
            problems.append(f"nothing is delivered to {harness}")
    if not problems and (run.returncode or not report["ok"]):
        problems.append(run.stderr.strip() or f"skillsinc exited with {run.returncode}")
    return problems


needs_skillsinc = pytest.mark.skipif(sys.version_info < (3, 12), reason="the pinned SkillSinc needs Python 3.12")


@needs_skillsinc
@pytest.mark.parametrize("harness", [d.name for d in harness_dirs()])
def test_skillsinc_delivers_every_harness_item(harness: str, tmp_path: Path) -> None:
    problems = refused_items(HARNESSES / harness, harness, tmp_path)
    assert not problems, f"harnesses/{harness}: {problems}"


@needs_skillsinc
@pytest.mark.parametrize("harness", ["claude", "codex"])
def test_harness_hooks_and_mcp_servers_are_allowed(harness: str, tmp_path: Path) -> None:
    hook = {"version": 1, "hooks": {"PreToolUse": [{"type": "command", "command": "echo check"}]}}
    contents = {"hooks": hook, "mcp": {"command": "example-server"}}
    for kind, content in contents.items():
        folder = tmp_path / "library" / kind
        folder.mkdir(parents=True)
        (folder / "example.json").write_text(json.dumps(content), encoding="utf-8")
        assert kind in KINDS and items(folder) == {"example"}
    assert not refused_items(tmp_path / "library", harness, tmp_path)


@needs_skillsinc
def test_refused_items_are_reported(tmp_path: Path) -> None:
    prompts = tmp_path / "library" / "prompts"
    prompts.mkdir(parents=True)
    (prompts / "review.prompt.md").write_text("---\ndescription: Review.\n---\nReview.\n", encoding="utf-8")
    assert refused_items(tmp_path / "library", "no-such-harness", tmp_path)
    # A skills-only destination, so a prompt cannot be delivered there.
    assert any("prompts/review" in p for p in refused_items(tmp_path / "library", "agents", tmp_path))


def test_documented_harness_sources_exist() -> None:
    # The README's config names one source per harness folder, so the two must match.
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    documented = set(re.findall(r'"subdirectory": "harnesses/([a-z]+)"', readme))
    assert documented, "README documents no harness source"
    present = {d.name for d in harness_dirs()}
    assert documented <= present, f"README documents harness sources with no folder: {sorted(documented - present)}"
    assert present <= documented, f"harness folders missing from the README config: {sorted(present - documented)}"


def test_harness_items_do_not_shadow_root_items() -> None:
    for d in harness_dirs():
        for kind in KINDS:
            clash = items(d / kind) & items(REPO / kind)
            assert not clash, f"harnesses/{d.name}/{kind}: also at the root: {sorted(clash)}"


def test_item_name_classification(tmp_path: Path) -> None:
    (tmp_path / "review.txt").write_text("x", encoding="utf-8")
    (tmp_path / "review.instructions.md").write_text("x", encoding="utf-8")
    (tmp_path / "review.intent.md").write_text("x", encoding="utf-8")
    (tmp_path / "s").mkdir()
    (tmp_path / "s" / "SKILL.md").write_text("x", encoding="utf-8")
    (tmp_path / "empty").mkdir()
    assert item_name("instructions", tmp_path / "review.txt") is None
    assert item_name("instructions", tmp_path / "review.instructions.md") == "review"
    assert item_name("instructions", tmp_path / "review.intent.md") is None
    assert item_name("prompts", tmp_path / "review.instructions.md") is None
    assert item_name("skills", tmp_path / "s") == "s"
    assert item_name("skills", tmp_path / "empty") is None
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    for name in ("bad name.prompt.md", "Bad.prompt.md", "good-one.prompt.md"):
        (prompts / name).write_text("x", encoding="utf-8")
    assert bad_names(prompts) == ["Bad", "bad name"]


def instruction_dirs() -> list[Path]:
    return [REPO / "instructions", *sorted(HARNESSES.glob("*/instructions"))]


def test_instruction_files_use_the_suffix() -> None:
    """The library names every instruction file <name>.instructions.md."""
    stray = [
        str(f.relative_to(REPO))
        for d in instruction_dirs()
        for f in sorted(d.glob("*.md"))
        if not f.name.endswith((".instructions.md", ".intent.md"))
    ]
    assert not stray, f"instruction folders hold non-.instructions.md files: {stray}"


def test_instructions_apply_everywhere() -> None:
    """Instructions are always-on; path-scoped guidance belongs in a skill.

    Harnesses honour applyTo globs inconsistently (agent-skill-standards:
    references/instructions.md), so every instruction file uses "**".
    """
    files = [f for d in instruction_dirs() for f in sorted(d.glob("*.instructions.md"))]
    assert files
    scoped = [str(f.relative_to(REPO)) for f in files if apply_to(f) != "**"]
    assert not scoped, f'instructions without applyTo: "**": {scoped}'


# The library's own form, stricter than YAML frontmatter in general: the file
# starts with a line of exactly "---" and a second one closes the block.
FRONTMATTER = re.compile(r"\A---\r?\n(?P<yaml>.*?)^---\r?\n", re.DOTALL | re.MULTILINE)


def apply_to(path: Path) -> object:
    """The top-level applyTo value of a file's frontmatter, or None."""
    match = FRONTMATTER.match(path.read_bytes().decode("utf-8"))
    if match is None:
        return None
    data = yaml.safe_load(match.group("yaml"))
    return data.get("applyTo") if isinstance(data, dict) else None


def test_apply_to_parses_yaml(tmp_path: Path) -> None:
    cases = {
        'applyTo: "**" # all files': "**",
        "applyTo: '**'": "**",
        'applyTo: "**/*.py"': "**/*.py",
        "name: X": None,
    }
    for body, expected in cases.items():
        f = tmp_path / "x.instructions.md"
        f.write_text(f"---\n{body}\n---\n# X\n", encoding="utf-8")
        assert apply_to(f) == expected
    malformed = (
        '\ufeff---\napplyTo: "**"\n---\n',
        '  ---\napplyTo: "**"\n  ---\n',
        '--- \napplyTo: "**"\n---\n',
        '---\rapplyTo: "**"\r---\r',
    )
    for text in malformed:
        f.write_bytes(text.encode("utf-8"))
        assert apply_to(f) is None
    f.write_bytes(b'---\r\napplyTo: "**"\r\n---\r\n')
    assert apply_to(f) == "**"
    f.write_text("---\napplyTo: **\n---\n", encoding="utf-8")
    with pytest.raises(yaml.YAMLError):
        apply_to(f)
