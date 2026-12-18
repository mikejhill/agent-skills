"""Every action ref in a skill doc matches the trusted-actions table."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("check_action_pins", Path(__file__).with_name("check_action_pins.py"))
pins = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pins)


def test_table_has_pins():
    table = pins.table_pins()
    assert table.get("actions/checkout", "").startswith("v")
    assert len(table) > 20


def test_every_doc_pin_matches_the_table():
    table = pins.table_pins()
    drift = [
        f"{path.relative_to(pins.REPO)}:{line}: {action}@{ref} (table: {table.get(action, 'no entry')})"
        for path, line, action, ref, text in pins.doc_pins(known=set(table))
        if pins.drifted(table, action, ref, text)
    ]
    assert not drift, "Pins differ from actions.md:\n" + "\n".join(drift)


@pytest.mark.parametrize(
    ("pin", "tags", "expected"),
    [
        ("v7", ["v6", "v7", "v7.0.1", "v6.0.0"], (False, "v7")),
        ("v6", ["v6", "v7", "v7.0.1"], (True, "v7")),
        # No floating tag for the newest major: recommend the exact release.
        ("v7", ["v7", "v7.6.0", "v10.4.0", "v10.3.3"], (True, "v10.4.0")),
        ("v10.3.3", ["v10.4.0", "v10.3.3"], (True, "v10.4.0")),
        ("v10.4.0", ["v10.4.0", "v11.0.0-rc.1"], (False, "v10.4.0")),
        ("v2", ["v2", "v2.9.3", "latest"], (False, "v2")),
        # Publishers that tag releases with majors only.
        ("v25", ["v25", "v26"], (True, "v26")),
        # Pinned to the newest major, but no floating tag exists for it.
        ("v10", ["v10.4.0", "v10.3.3", "v7"], (True, "v10.4.0")),
        # Exact pin on a publisher whose newest major has only a floating tag.
        ("v1.2.3", ["v1.2.3", "v2"], (True, "v2")),
    ],
)
def test_verdict(pin, tags, expected):
    assert pins.verdict(pin, tags) == expected


def test_uninterpretable_tags_are_an_error():
    with pytest.raises(ValueError):
        pins.verdict("v1", ["nightly", "latest"])


def test_doc_pins_capture_the_whole_ref(tmp_path):
    (tmp_path / "x.md").write_text(
        "uses: actions/checkout@v7-beta\nSee `actions/cache@v6`.\nRun `go install example.org/team/tool@v1.2.3`.\n",
        encoding="utf-8",
    )
    found = pins.doc_pins([tmp_path], known={"actions/cache"})
    assert [(a, r) for _, _, a, r, _ in found] == [
        ("actions/checkout", "v7-beta"),
        ("actions/cache", "v6"),
    ]


def test_harness_skill_trees_are_scanned():
    assert pins.SKILLS in pins.skill_roots()
    assert all(root.name == "skills" for root in pins.skill_roots())


def test_named_refs_are_compared():
    table = {"some-org/branch-released": "release/v1"}
    assert not pins.drifted(table, "some-org/branch-released", "release/v1")
    assert pins.drifted(table, "some-org/branch-released", "release/v2")
    assert not pins.drifted(table, "my-org/.github", "main")
    assert pins.drifted(table, "someone/unlisted-action", "v3")


def test_sha_pins_must_match_the_recorded_commit():
    shas = {"dependabot/fetch-metadata": ("v3.1.0", "25dd0e34f4fe68f24cc83900b1fe3fe149efef98")}
    sha = "25dd0e34f4fe68f24cc83900b1fe3fe149efef98"
    table = {"dependabot/fetch-metadata": "v3"}
    ok = pins.drifted
    assert not ok(table, "dependabot/fetch-metadata", sha, f"uses: x@{sha} # v3.1.0", shas)
    assert ok(table, "dependabot/fetch-metadata", sha, f"uses: x@{sha} # v3.0.0", shas)
    assert ok(table, "dependabot/fetch-metadata", sha, f"uses: x@{sha}", shas)
    assert ok(table, "dependabot/fetch-metadata", "0" * 40, f"uses: x@{'0' * 40} # v3.1.0", shas)
    assert ok(table, "astral-sh/setup-uv", sha, f"uses: x@{sha} # v3.1.0", shas)
    assert ok(table, "dependabot/fetch-metadata", sha, f"uses: x@{sha} # v3.1.0-rc.1", shas)
    assert ok({"dependabot/fetch-metadata": "v4"}, "dependabot/fetch-metadata", sha, f"uses: x@{sha} # v3.1.0", shas)


def test_table_records_commit_pins():
    assert pins.sha_pins()["dependabot/fetch-metadata"][0].startswith("v3.")
