"""Action pins in skill docs: one source, kept current.

The trusted-actions table in skills/github-actions/references/actions.md is
the single source for action refs. Offline, `doc_pins` and `table_pins` let a
test require every `owner/repo@vN` in a skill doc to match the table. Online
(`--online`), this script compares each table pin with the publisher's newest
release tag and writes a Markdown report for the weekly workflow, which opens
or closes one issue from it.

Run from the repository root:

    python .github/ci/check_action_pins.py --online --report pins.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "skills"
TABLE = SKILLS / "github-actions" / "references" / "actions.md"
# owner/repo, optional sub-path, then a version ref (vN, vN.N, vN.N.N).
# The whole ref is captured (v7-beta, release/v1, stable), minus trailing punctuation.
PIN = re.compile(r"\b([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?:/[A-Za-z0-9_./-]+)?@([A-Za-z0-9_](?:[A-Za-z0-9_./-]*[A-Za-z0-9_])?)")
VERSIONED = re.compile(r"^v\d")
RELEASE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
MAJOR = re.compile(r"^v(\d+)$")
# Logs record history, so old refs there are expected.
SKIP_NAMES = {"INTENT.md"}


def table_pins(path: Path = TABLE) -> dict[str, str]:
    """Map owner/repo to the ref in the table's backticked entries."""
    pins: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        for code in re.findall(r"`([^`]+)`", line):
            m = PIN.fullmatch(code)
            if m:
                pins.setdefault(m.group(1), m.group(2))
    return pins


SHA = re.compile(r"^[0-9a-f]{40}$")
SHA_ROW = re.compile(r"^\|\s*`([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)`\s*\|\s*`(v\d+\.\d+\.\d+)`\s*\|\s*`([0-9a-f]{40})`\s*\|")


def sha_pins(path: Path = TABLE) -> dict[str, tuple[str, str]]:
    """Map owner/repo to (release, commit) for the table's commit pins used in examples."""
    pins: dict[str, tuple[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := SHA_ROW.match(line):
            pins[m.group(1)] = (m.group(2), m.group(3))
    return pins


def drifted(table: dict[str, str], action: str, ref: str, line: str = "", shas: dict[str, tuple[str, str]] | None = None) -> bool:
    """A known action must use the table's exact ref; an unknown one may not use a version.

    A full commit SHA must be the one recorded for that action in the table's
    commit pins, with its release as the line's comment (`# vX.Y.Z`).
    """
    if SHA.match(ref):
        shas = sha_pins() if shas is None else shas
        tag = re.search(r"#\s*(v\d+\.\d+\.\d+)(?![\w.-])", line)
        if not (tag and shas.get(action) == (tag.group(1), ref)):
            return True
        # The commit pin must stay on the curated table's release line.
        curated = table.get(action, "")
        return bool(curated) and not (tag.group(1) == curated or tag.group(1).startswith(curated + "."))
    if action in table:
        return table[action] != ref
    return bool(VERSIONED.match(ref))


def skill_roots() -> list[Path]:
    """The root skills/ tree plus each harnesses/<harness>/skills/ tree."""
    return [SKILLS, *sorted((REPO / "harnesses").glob("*/skills"))]


def doc_pins(roots: list[Path] | None = None, known: set[str] | None = None) -> list[tuple[Path, int, str, str, str]]:
    """Versioned action refs in skill Markdown: (file, line number, action, ref, line text).

    A ref counts on a `uses:` line, or anywhere when its action is in `known`
    (the table), so prose such as `go install host/org/tool@v1.2.3` is ignored.
    """
    known = known or set()
    found = []
    paths = sorted(p for root in (roots or skill_roots()) for p in root.rglob("*.md"))
    for path in paths:
        if path.name in SKIP_NAMES:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for m in PIN.finditer(line):
                if "uses:" in line or m.group(1) in known:
                    found.append((path, number, m.group(1), m.group(2), line))
    return found


def parse(tags: list[str]) -> tuple[set[int], dict[int, tuple[int, int, int]]]:
    """Majors with any stable tag (vN or vN.N.N), and the newest vN.N.N per major."""
    majors: set[int] = set()
    exact: dict[int, tuple[int, int, int]] = {}
    for tag in tags:
        if m := MAJOR.match(tag):
            majors.add(int(m.group(1)))
        elif m := RELEASE.match(tag):
            version = tuple(int(p) for p in m.groups())
            majors.add(version[0])
            exact[version[0]] = max(exact.get(version[0], version), version)
    return majors, exact


def verdict(pin: str, tags: list[str]) -> tuple[bool, str]:
    """(stale, recommended ref) for one pin, given the action's tag names.

    Raises ValueError when no tag can be interpreted, so the check reports
    itself incomplete instead of calling the pin current.
    """
    majors, exact = parse(tags)
    if not majors:
        raise ValueError("no stable version tags")
    top = max(majors)
    want = f"v{top}" if f"v{top}" in tags else "v{}.{}.{}".format(*exact[top])
    if MAJOR.match(pin):
        # A floating pin is current only if it is the newest major and that tag exists.
        return pin != want, want
    newest = exact.get(top)
    if newest is None:
        return True, want
    best = "v{}.{}.{}".format(*newest)
    return pin != best, best


def fetch_tags(action: str, token: str | None) -> list[str]:
    url = f"https://api.github.com/repos/{action}/git/matching-refs/tags/v"
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        refs = json.load(response)
    # Keep namespaces (refs/tags/v1/v2.0.0 stays v1/v2.0.0) so the parser rejects them.
    return [ref["ref"].removeprefix("refs/tags/") for ref in refs]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--online", action="store_true", help="compare the table with the latest releases")
    parser.add_argument("--report", type=Path, help="write the Markdown report here")
    args = parser.parse_args(argv)

    table = table_pins()
    if not args.online:
        drift = [(p, n, a, r) for p, n, a, r, t in doc_pins(known=set(table)) if drifted(table, a, r, t)]
        for path, number, action, ref in drift:
            print(f"{path.relative_to(REPO)}:{number}: {action}@{ref}, table has {table.get(action, 'no entry')}")
        return 1 if drift else 0

    token = os.environ.get("GITHUB_TOKEN")
    rows, errors = [], []
    # Commit pins are frozen at an exact release, so compare that release too.
    checks = sorted(table.items()) + sorted((a, release) for a, (release, _) in sha_pins().items())
    for action, pin in checks:
        if not VERSIONED.match(pin):
            continue  # named refs (stable, release/v1) have no version to compare
        try:
            stale, want = verdict(pin, fetch_tags(action, token))
        except (urllib.error.URLError, ValueError, KeyError) as exc:
            errors.append(f"- `{action}`: {exc}")
            continue
        if stale:
            rows.append(f"| `{action}` | `{pin}` | `{want}` |")
    lines = []
    if rows:
        lines += ["| Action | Table | Latest |", "| --- | --- | --- |", *rows, ""]
        lines.append(
            "Update `skills/github-actions/references/actions.md` (both tables) and every example that uses these "
            "actions, after checking each release's breaking changes."
        )
    if errors:
        lines += ["", "Could not check:", *errors]
    report = "\n".join(lines) + "\n" if lines else ""
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    sys.stdout.write(report or "All pins current.\n")
    # 1: stale pins found; 2: the check itself was incomplete.
    return 2 if errors else 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main())
