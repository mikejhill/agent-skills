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
PIN = re.compile(r"\b([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?:/[A-Za-z0-9_./-]+)?@(v\d+(?:\.\d+){0,2})\b")
RELEASE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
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


def doc_pins(root: Path = SKILLS) -> list[tuple[Path, int, str, str]]:
    """Every versioned action ref in skill Markdown: (file, line, action, ref)."""
    found = []
    for path in sorted(root.rglob("*.md")):
        if path.name in SKIP_NAMES:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for m in PIN.finditer(line):
                found.append((path, number, m.group(1), m.group(2)))
    return found


def newest(tags: list[str]) -> tuple[int, int, int] | None:
    """Highest stable vX.Y.Z among tags; prereleases and other names are ignored."""
    versions = [tuple(int(p) for p in m.groups()) for m in map(RELEASE.match, tags) if m]
    return max(versions) if versions else None


def verdict(pin: str, tags: list[str]) -> tuple[bool, str]:
    """(stale, recommended ref) for one pin, given the action's tag names."""
    latest = newest(tags)
    if latest is None:
        return False, pin
    major = f"v{latest[0]}"
    exact = "v{}.{}.{}".format(*latest)
    if re.fullmatch(r"v\d+", pin):
        if pin == major:
            return False, pin
        # Prefer a floating major tag; publishers that stopped moving it get the exact release.
        return True, major if major in tags else exact
    return pin != exact, exact


def fetch_tags(action: str, token: str | None) -> list[str]:
    url = f"https://api.github.com/repos/{action}/git/matching-refs/tags/v"
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        refs = json.load(response)
    return [ref["ref"].rsplit("/", 1)[-1] for ref in refs]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--online", action="store_true", help="compare the table with the latest releases")
    parser.add_argument("--report", type=Path, help="write the Markdown report here")
    args = parser.parse_args(argv)

    table = table_pins()
    if not args.online:
        drift = [(p, n, a, r) for p, n, a, r in doc_pins() if table.get(a) != r]
        for path, number, action, ref in drift:
            print(f"{path.relative_to(REPO)}:{number}: {action}@{ref}, table has {table.get(action, 'no entry')}")
        return 1 if drift else 0

    token = os.environ.get("GITHUB_TOKEN")
    rows, errors = [], []
    for action, pin in sorted(table.items()):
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
            "Update `skills/github-actions/references/actions.md` and every example that uses these actions, "
            "after checking each release's breaking changes."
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
