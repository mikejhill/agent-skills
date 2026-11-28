"""Checks for the harness-folder convention (README: Harness-specific items).

Items for one harness live under harnesses/<harness>/<kind>/. Each harness
folder is a separate SkillSinc source routed to that harness alone, so:

- <harness> must be a SkillSinc profile that a route can target;
- only kind folders that profile writes may appear inside it
  (`skillsinc harnesses`), or the route silently delivers nothing;
- each kind folder holds only entries SkillSinc reads as items;
- an item name may not also exist at the root, or one destination would get
  two different items with the same name;
- a harness folder may not be empty, because a configured source whose
  folder is missing fails.

It also checks that every instruction file is always-on (applyTo "**").
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
HARNESSES = REPO / "harnesses"
# Kinds each SkillSinc profile writes (`skillsinc harnesses`, SkillSinc 0.10).
PROFILE_KINDS = {
    "claude": {"skills", "instructions", "agents", "prompts", "mcp", "resources", "hooks"},
    "codex": {"instructions", "agents", "mcp"},
    "copilot": {"skills", "instructions", "agents", "mcp", "resources", "hooks"},
    "vscode": {"instructions", "agents", "prompts", "mcp"},
}
# File suffix SkillSinc reads per kind; skills are folders with a SKILL.md.
SUFFIX = {
    "instructions": ".instructions.md",
    "agents": ".agent.md",
    "prompts": ".prompt.md",
    "mcp": ".json",
    "resources": ".md",
    "hooks": ".json",
}
KINDS = {"skills", *SUFFIX}
# AGENTS.md: names are lowercase and hyphen-separated.
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def item_name(kind: str, path: Path) -> str | None:
    """The item name SkillSinc gives this entry, or None if it is not an item."""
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


def test_harness_folders_are_profiles() -> None:
    for d in harness_dirs():
        assert d.is_dir(), f"{d.relative_to(REPO)}: expected a folder"
        assert d.name in PROFILE_KINDS, f"harnesses/{d.name}: not one of {sorted(PROFILE_KINDS)}"


def test_harness_folders_hold_supported_kinds_only() -> None:
    for d in harness_dirs():
        children = [p for p in d.iterdir() if not p.name.startswith(".")]
        assert children, f"harnesses/{d.name} is empty; remove it and its SkillSinc source"
        allowed = PROFILE_KINDS.get(d.name, set())
        for child in children:
            rel = child.relative_to(REPO).as_posix()
            assert child.is_dir() and child.name in KINDS, f"{rel}: only kind folders {sorted(KINDS)} belong here"
            assert child.name in allowed, f"{rel}: SkillSinc's {d.name} profile does not write {child.name}"
            assert items(child), f"{rel} holds no item SkillSinc reads"
            assert not stray(child), f"{rel}: not items SkillSinc reads: {stray(child)}"
            assert not bad_names(child), f"{rel}: names must be lowercase and hyphen-separated: {bad_names(child)}"


def test_documented_harness_sources_exist() -> None:
    # The README's config names one source per harness folder; a missing folder fails that source.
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
    """SkillSinc also reads plain .md files as instructions; the library uses .instructions.md only."""
    stray = [
        str(f.relative_to(REPO))
        for d in instruction_dirs()
        for f in sorted(d.glob("*.md"))
        if not f.name.endswith((".instructions.md", ".intent.md"))
    ]
    assert not stray, f"instruction folders hold non-.instructions.md files: {stray}"


def test_instructions_apply_everywhere() -> None:
    """Instructions are always-on; path-scoped guidance belongs in a skill.

    Harnesses honour applyTo globs inconsistently (agent-context:
    references/instructions.md), so every instruction file uses "**".
    """
    files = [f for d in instruction_dirs() for f in sorted(d.glob("*.instructions.md"))]
    assert files
    scoped = [str(f.relative_to(REPO)) for f in files if apply_to(f) != "**"]
    assert not scoped, f'instructions without applyTo: "**": {scoped}'


# SkillSinc's frontmatter grammar (skillsinc/frontmatter.py): fences at column
# zero, only ASCII spaces or tabs after them, \n or \r\n line endings.
FENCE = re.compile(r"\A---[ \t]*\r?\n(?P<yaml>.*?)^---[ \t]*(?:\r?\n|\Z)", re.DOTALL | re.MULTILINE)


def apply_to(path: Path) -> object:
    """The parsed top-level applyTo value of a file's frontmatter, or None, read as SkillSinc reads it."""
    match = FENCE.match(path.read_bytes().decode("utf-8-sig"))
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
    f.write_text('\ufeff---\napplyTo: "**"\n---\n', encoding="utf-8")
    assert apply_to(f) == "**"
    for text in ('  ---\napplyTo: "**"\n  ---\n', '---\u00a0\napplyTo: "**"\n---\n', '---\rapplyTo: "**"\r---\r'):
        f.write_text(text, encoding="utf-8", newline="")
        assert apply_to(f) is None
    f.write_text('---\r\napplyTo: "**"\r\n---\r\n', encoding="utf-8", newline="")
    assert apply_to(f) == "**"
    f.write_text("---\napplyTo: **\n---\n", encoding="utf-8")
    with pytest.raises(yaml.YAMLError):
        apply_to(f)
