"""Checks that the agent-skills plugin covers skills/ (README: Claude.ai).

The plugin selects skills from the shared folder by path, so a new skill would
be missing from claude.ai without anyone noticing. Every skill must be either
in the plugin's list or in the README's table of skills left out.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def library_skills() -> set[str]:
    return {p.parent.name for p in (REPO / "skills").glob("*/SKILL.md")}


def plugin_entry() -> dict:
    catalog = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    return next(p for p in catalog["plugins"] if p["name"] == "agent-skills")


def left_out_skills() -> set[str]:
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    section = re.search(r"^### Claude\.ai\n(.*?)^## ", readme, re.MULTILINE | re.DOTALL)
    assert section, "README has no Claude.ai section"
    return set(re.findall(r"^\| `([a-z0-9-]+)` \|", section[1], re.MULTILINE))


def test_every_skill_is_listed_or_left_out() -> None:
    paths = plugin_entry()["skills"]
    assert all(p.startswith("./skills/") for p in paths), paths
    assert len(paths) == len(set(paths)), "duplicate paths"
    listed = {p.removeprefix("./skills/") for p in paths}
    left_out = left_out_skills()
    assert left_out, "README names no skill left out"
    assert not listed & left_out, f"both listed and left out: {sorted(listed & left_out)}"
    missing = library_skills() - listed - left_out
    assert not missing, f"add to marketplace.json or to the README's table: {sorted(missing)}"
    unknown = (listed | left_out) - library_skills()
    assert not unknown, f"no such skill: {sorted(unknown)}"


def test_plugin_follows_commits() -> None:
    # A version would hold installs back until someone raises it. A root manifest
    # could set one too, and would make the whole skills/ folder load.
    assert "version" not in plugin_entry()
    assert not (REPO / ".claude-plugin" / "plugin.json").exists()


def test_claude_ai_accepts_the_entry() -> None:
    # Without a plugin.json, claude.ai drops an entry that does not set this,
    # although claude plugin validate and Claude Code accept it.
    assert plugin_entry().get("strict") is False
