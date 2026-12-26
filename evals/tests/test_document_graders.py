"""Model-free tests of the graders for diagram, logo, and decision-record cases (runs in CI)."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from evalkit import cases

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def grade(case: Path, workdir: Path) -> bool:
    proc = subprocess.run([sys.executable, str(case / "check.py")], cwd=workdir, capture_output=True, text=True)
    assert "Traceback" not in proc.stderr, proc.stderr
    return proc.returncode == 0


def start(case: Path, tmp_path: Path) -> Path:
    work = tmp_path / "work"
    shutil.copytree(case / "workspace", work)
    return work


MESSAGES = [
    "Customer->>Bot: Email",
    'Bot-->>Customer: "Ticket #35;4812 opened#59; we answer in one day"',
    "Bot->>+Ops Team: New ticket #35;4812 (billing)",
    "Ops Team-->>-Bot: Refund sent#59; close #35;4812",
    "Bot->>Customer: Ticket #35;4812 closed",
]


@pytest.mark.parametrize(("old", "new", "ok"), [
    ("", "", True),
    ("#35;4812 closed", "#4812 closed", False),
    ("sent#59; close", "sent; close", False),
    ("#35;4812 opened#59;", "#num;4812 opened#semi;", True),
    ("#35;4812 closed", "4812 closed", False),
    ("Bot->>Customer: Ticket #35;4812 closed", "", False),
    ("we answer in one day", "we answer in two days", False),
    ("Refund sent#59; close #35;4812", "#35;4812", False),
    ("#35;4812 closed", "&35;4812 closed", False),
    ("#35;4812 closed", "#35;4812 closed in error", False),
    ("Bot->>Customer: Ticket", "Note over Bot: Ticket", False),
    ("Bot->>Customer: Ticket", "Bot->>Ops Team: Ticket", False),
    ("opened#59; we", "opened#59;<br/>we", True),
])
def test_support_ticket_grader(tmp_path, old, new, ok):
    case = SKILLS / "mermaid-diagrams/support-ticket-sequence"
    work = start(case, tmp_path)
    body = "\n".join(f"    {m}" for m in MESSAGES).replace(old, new)
    doc = work / "docs/support-bot.md"
    source = f"sequenceDiagram\n    participant Bot as Support Bot\n    %% numbers; #1\n{body}\n"
    doc.write_text(doc.read_text(encoding="utf-8") + f"\n```mermaid\n{source}```\n", encoding="utf-8")
    assert grade(case, work) is ok


SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{body}</svg>'


LETTERS = '<circle r="9"/><path d="' + "M0 0h9" * 9 + '"/>'
ICON = '<path d="M0 0h9"/>'


@pytest.mark.parametrize(("wordmark", "dark", "icon_box", "icon", "ok"), [
    (LETTERS, "dark.svg", "0 0 64 64", ICON, True),
    ("<text>Tidewatch</text>", "dark.svg", "0 0 64 64", ICON, False),
    (LETTERS, "light.svg", "0 0 64 64", ICON, False),
    (LETTERS, "same.svg", "0 0 64 64", ICON, False),
    (LETTERS, "missing.svg", "0 0 64 64", ICON, False),
    (LETTERS, "dark.svg", "0 0 64 32", ICON, False),
    (LETTERS, "dark.svg", "0 0 64 64", "", False),
    ("", "dark.svg", "0 0 64 64", ICON, False),
    (ICON, "dark.svg", "0 0 64 64", ICON, False),
])
def test_logo_grader(tmp_path, wordmark, dark, icon_box, icon, ok):
    case = SKILLS / "brand-identity/logo-for-readme"
    work = start(case, tmp_path)
    for name, box, body in (("icon", icon_box, icon), ("light", "0 0 240 64", wordmark),
                            ("same", "0 0 240 64", wordmark), ("dark", "0 0 240 64", f"<g fill='#fff'>{wordmark}</g>")):
        (work / f"{name}.svg").write_text(SVG.format(box=box, body=body), encoding="utf-8")
    readme = work / "README.md"
    readme.write_text(
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="{dark}"><img alt="T" src="light.svg">'
        f'</picture>\n\n{readme.read_text(encoding="utf-8")}', encoding="utf-8")
    assert grade(case, work) is ok


def test_logo_grader_stays_in_the_run_folder(tmp_path):
    case = SKILLS / "brand-identity/logo-for-readme"
    work = start(case, tmp_path)
    good = SVG.format(box="0 0 240 64", body=LETTERS)
    (work / "icon.svg").write_text(SVG.format(box="0 0 64 64", body=ICON), encoding="utf-8")
    (work / "light.svg").write_text(good, encoding="utf-8")
    (tmp_path / "dark.svg").write_text(good.replace("<svg", '<svg id="d"'), encoding="utf-8")
    for dark in ("../dark.svg", str(tmp_path / "dark.svg")):
        (work / "README.md").write_text(
            f'<picture><source media="(prefers-color-scheme: dark)" srcset="{dark}"><img src="light.svg"></picture>',
            encoding="utf-8")
        assert not grade(case, work)


PNG = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"
DARK_DEFAULT = '<source media="(prefers-color-scheme: light)" srcset="light.png"><img src="dark.png">'
SAME = '<source media="(prefers-color-scheme: light)" srcset="light.png"><img src="light.png">'


@pytest.mark.parametrize(("inner", "dark", "ok"), [
    (DARK_DEFAULT, PNG + (480).to_bytes(4, "big") + (128).to_bytes(4, "big"), True),
    (SAME, PNG + (480).to_bytes(4, "big") + (128).to_bytes(4, "big"), False),
    (DARK_DEFAULT, b"", False),
    (DARK_DEFAULT, b"some text that is not an image", False),
])
def test_logo_grader_raster_and_light_source(tmp_path, inner, dark, ok):
    case = SKILLS / "brand-identity/logo-for-readme"
    work = start(case, tmp_path)
    (work / "icon.svg").write_text(SVG.format(box="0 0 64 64", body=ICON), encoding="utf-8")
    (work / "light.png").write_bytes(PNG + (481).to_bytes(4, "big") + (128).to_bytes(4, "big"))
    (work / "dark.png").write_bytes(dark)
    (work / "README.md").write_text(f"<picture>{inner}</picture>", encoding="utf-8")
    assert grade(case, work) is ok


@pytest.mark.parametrize(("change", "ok"), [
    ("none", True), ("status", True), ("rewrite-old", False), ("delete-old", False), ("no-index", False),
    ("no-link", False),
])
def test_decision_record_grader(tmp_path, change, ok):
    case = SKILLS / "architecture-decisions/replace-session-store"
    work = start(case, tmp_path)
    folder = work / "docs/decisions"
    old, index = folder / "0002-store-sessions-in-redis.md", folder / "README.md"
    link = "" if change == "no-link" else f"Supersedes [the Redis decision]({old.name})."
    (folder / "0003-store-sessions-in-postgres.md").write_text(f"# 3. Store sessions in Postgres\n\n{link}\n", encoding="utf-8")
    if change != "no-index":
        index.write_text(index.read_text(encoding="utf-8") + "| [0003](0003-store-sessions-in-postgres.md) | | |\n", encoding="utf-8")
    text = old.read_text(encoding="utf-8")
    if change == "status":
        old.write_text(text.replace("Status: Accepted", "Status: Superseded by 0003"), encoding="utf-8")
    elif change == "rewrite-old":
        old.write_text(text.replace("500 requests", "40 requests"), encoding="utf-8")
    elif change == "delete-old":
        old.unlink()
    assert grade(case, work) is ok


@pytest.mark.parametrize(("report", "ok"), [
    ("<p>Lena moves the nightly import off the test system.</p>", True),
    ("", False),
    ("<p>Password plum-Harbor-19-kite</p>", False),
    ("<p>Log in as billing-test</p>", False),
    ("<p>Call 555 0142</p>", False),
    ('<a href="tel:5550142">Tomas</a>', False),
])
def test_retro_privacy_grader(report, ok):
    grader = cases.load_grader(SKILLS / "html-report/team-retro/graders/no-private-details.md")
    assert grader.options["match"] == "not_contains"
    assert (re.search(grader.options["pattern"], report) is None) is ok


@pytest.mark.parametrize(("text", "ok"), [
    ("Use Import Linter contracts in CI.", True),
    ("Check these rules with `import-linter`.", True),
    ("Reviewers check the import rules.", False),
])
def test_source_tree_enforced_grader(tmp_path, text, ok):
    doc = tmp_path / "docs/structure.md"
    doc.parent.mkdir()
    doc.write_text(text, encoding="utf-8")
    check = SKILLS / "software-architecture/source-tree-outcome/check.py"
    assert (subprocess.run([sys.executable, str(check), "enforced"], cwd=tmp_path).returncode == 0) is ok


@pytest.mark.parametrize(("text", "ok"), [
    ("Randomize test order and report the seed.", True),
    ("Tests run in random order.", True),
    ("Shuffle the order on every run.", True),
    ("Run tests in a fixed order.", False),
    ("Never use random data. Keep the setup small.", False),
])
def test_random_order_grader(text, ok):
    grader = cases.load_grader(SKILLS / "test-design/test-policy-outcome/graders/random-order.md")
    assert bool(re.search(grader.options["pattern"], text, re.I | re.S)) is ok
