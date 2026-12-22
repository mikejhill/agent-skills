"""Model-free checks on every eval case (runs in CI)."""

from __future__ import annotations

import json
import re
import warnings
from pathlib import Path

import pytest
import yaml

from evalkit import cases, frontmatter

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parent
ALL = cases.discover(EVALS)
CASE_FILES = sorted(EVALS.glob("skills/*/*/prompt.md")) + sorted(EVALS.glob("skills/*/*/graders/*.md"))


def test_cases_exist():
    assert ALL, "no eval cases found"


@pytest.mark.parametrize("path", CASE_FILES, ids=lambda p: p.relative_to(EVALS).as_posix())
def test_frontmatter_matches_full_yaml(path):
    fm, _ = frontmatter.split(path.read_text(encoding="utf-8"))
    assert frontmatter.parse(fm) == (yaml.safe_load(fm) or {})


@pytest.mark.parametrize("case", ALL, ids=lambda c: c.id)
def test_skill_exists(case):
    assert cases.find_skill_dir(REPO, case.skill), f"no skill named {case.skill}"


@pytest.mark.parametrize("case", ALL, ids=lambda c: c.id)
def test_prompt_does_not_name_skill(case):
    words = re.escape(case.skill).replace(r"\-", r"[-\s]")
    assert not re.search(words, case.prompt, re.I), "phrase prompts as a user would, without the skill's name"


@pytest.mark.parametrize("case", ALL, ids=lambda c: c.id)
def test_skill_checks_name_their_skill(case):
    for g in case.graders:
        if g.is_skill_check:
            assert case.skill in str(g.options.get("input_match", "")), f"{g.name} must match {case.skill}"
    if case.kind in ("trigger", "no-trigger"):
        assert any(g.is_skill_check for g in case.graders), "trigger cases need a tool_used: Skill grader"
    if case.kind == "no-trigger":
        checks = [g for g in case.graders if g.is_skill_check]
        assert all(g.options.get("min") == 0 and g.options.get("max") == 0 and g.arm == "both" for g in checks), (
            "use min: 0, max: 0 and arm: both"
        )


def test_each_skill_with_cases_has_trigger_and_no_trigger():
    kinds = {}
    for c in ALL:
        kinds.setdefault(c.skill, set()).add(c.kind)
    for skill, ks in kinds.items():
        if user_invoked_only(skill):
            # The skill must never load on its own, so its outcome cases have to call it.
            assert "no-trigger" in ks and "trigger" not in ks, (
                f"{skill} sets disable-model-invocation: use no-trigger cases, plus outcome cases with invoke: true")
            uncalled = [c.id for c in ALL if c.skill == skill and c.kind == "outcome" and not c.invoke]
            assert not uncalled, f"add invoke: true, because the skill cannot load itself: {uncalled}"
        else:
            assert {"trigger", "no-trigger"} <= ks, f"{skill}: add at least one trigger and one no-trigger case"


def user_invoked_only(skill):
    import re

    path = cases.find_skill_dir(REPO, skill) / "SKILL.md"
    head = path.read_text(encoding="utf-8").split("---")[1]
    return bool(re.search(r"^disable-model-invocation:\s*true\s*$", head, re.M))


def test_baseline_keys_match_cases():
    ids = {c.id for c in ALL}
    for path in sorted((EVALS / "baseline").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data.get("schema") == 2 and "models" in data, f"{path.name}: expected schema 2"
        stale = {cid for m in data["models"].values() for cid in m.get("cases", {})} - ids
        assert not stale, f"{path.name} has results for missing cases: {sorted(stale)}"


def test_coverage_report():
    """Warn (not fail) while the library is being covered; see evals/README.md."""
    covered = {c.skill for c in ALL}
    skills = {p.parent.name for p in REPO.glob("skills/*/SKILL.md")}
    missing = sorted(skills - covered)
    if missing:
        warnings.warn(f"{len(missing)} skill(s) have no eval cases: {', '.join(missing)}", stacklevel=1)
