"""The Dependabot auto-merge workflow: its update-type parser, and the skill's copy of the file."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
WORKFLOW = ROOT / ".github/workflows/dependabot-auto-merge.yml"
REFERENCE = ROOT / "skills/github-actions/references/dependabot.md"
MINOR, MAJOR, UNKNOWN = "version-update:semver-minor", "version-update:semver-major", "null"


def message(body, *entries):
    """A Dependabot commit message; each entry is (name, version, type) with an optional update-type."""
    listed = ""
    for name, version, dependency_type, *update_type in entries:
        listed += f"- dependency-name: {name}\n  dependency-version: {version}\n  dependency-type: {dependency_type}\n"
        listed += "".join(f"  update-type: {t}\n" for t in update_type)
    return f"build: bump\n\n{body}\n\n---\nupdated-dependencies:\n{listed}...\n\nSigned-off-by: dependabot[bot]\n"


def types(text):
    program = re.search(r"\| awk '\n(.*?)'\)", WORKFLOW.read_text(encoding="utf-8"), re.S).group(1)
    run = subprocess.run(["awk", program], input=text.encode(), capture_output=True, check=True)
    return run.stdout.decode().split()


def test_the_skill_ships_this_workflow():
    shown = re.search(r"```yaml\n# \.github/workflows/dependabot-auto-merge\.yml\n(.*?)```",
                      REFERENCE.read_text(encoding="utf-8"), re.S).group(1)
    assert shown == WORKFLOW.read_text(encoding="utf-8")


@pytest.mark.skipif(os.name == "nt" or not shutil.which("awk"), reason="the workflow runs on Linux")
@pytest.mark.parametrize(("text", "expected"), [
    # Indirect updates have no update-type.
    (message("Bumps [docutils](https://x/y) from 0.23 to 0.23.1.", ("docutils", "0.23.1", "indirect")), [MINOR]),
    (message("Bumps [glob](https://x/y) from 13.0.5 to 14.0.9.", ("glob", "14.0.9", "indirect")), [MAJOR]),
    (message("Updates `@babel/core` from 7.1.0 to 7.2.0", ('"@babel/core"', "7.2.0", "indirect")), [MINOR]),
    # Dependabot's own type wins, and each entry is judged alone.
    (message("Updates `a` from 1.0.0 to 1.1.0\n\nUpdates `b` from 1.0.0 to 2.0.0",
             ("a", "1.1.0", "direct:production", "version-update:semver-minor"), ("b", "2.0.0", "indirect")), [MINOR, MAJOR]),
    # Two copies of one package, each with its own target.
    (message("Updates `a` from 1.0.0 to 1.0.1\n\nUpdates `a` from 2.0.0 to 2.0.1",
             ("a", "1.0.1", "indirect"), ("a", "2.0.1", "indirect")), [MINOR, MINOR]),
    (message("Updates `a` from 1.0.0 to 1.0.1\n\nUpdates `a` from 2.0.0 to 3.0.0",
             ("a", "1.0.1", "indirect"), ("a", "3.0.0", "indirect")), [MINOR, MAJOR]),
    # A copy that moved but is not in the list.
    (message("Updates `a` from 1.0.0 to 1.0.1\n\nUpdates `a` from 2.0.0 to 3.0.0", ("a", "1.0.1", "indirect")), [UNKNOWN]),
    (message("Updates `a` from 1.0.0 to 1.0.1\n\nUpdates `b` from 1.0.0 to 2.0.0", ("a", "1.0.1", "indirect")), [UNKNOWN]),
    # One listed copy cannot vouch for another that reached the same version by a major step.
    (message("Updates `a` from 1.0.0 to 2.1.0\n\nUpdates `a` from 2.0.0 to 2.1.0\n\nUpdates `b` from 1.0.0 to 1.0.1",
             ("a", "2.1.0", "indirect", MINOR), ("b", "1.0.1", "indirect")), [MINOR, UNKNOWN]),
    # Two copies, and only one says where it came from.
    (message("Updates `a` from 2.0.0 to 2.1.0\n\nUpdates `a` to 2.1.0",
             ("a", "2.1.0", "indirect"), ("a", "2.1.0", "indirect")), [UNKNOWN, UNKNOWN]),
    # YAML quotes a version that looks like a number.
    (message("Bumps [a](https://x/y) from 1.1 to 1.2.", ("a", "'1.2'", "indirect")), [MINOR]),
    # Two copies of one package that move differently to the same version.
    (message("Updates `a` from 1.0.0 to 2.0.0\n\nUpdates `a` from 2.0.0 to 2.0.0", ("a", "2.0.0", "indirect")), [UNKNOWN]),
    # No plain versions, no line for this package, or a line for another version.
    (message(f"Bumps [x/y](https://x/y) from {'a1' * 20} to {'b2' * 20}.", ("x/y", "b2" * 20, "direct:production")), [UNKNOWN]),
    (message("Bumps [a](https://x/y) from 1.0.0-rc.1 to 1.0.0.", ("a", "1.0.0", "indirect")), [UNKNOWN]),
    (message("Updates the requirements on [uv-build](https://x/y) to permit the latest version.",
             ("uv-build", "0.14.0", "direct:development")), [UNKNOWN]),
    (message("Bumps [a](https://x/y) from 1.0.0 to 1.1.0.", ("b", "1.1.0", "indirect")), [UNKNOWN]),
    (message("Bumps [a](https://x/y) from 1.0.0 to 1.1.0.", ("a", "3.0.0", "indirect")), [UNKNOWN]),
    # An unfinished list prints nothing, which leaves the PR for a person.
    ("Bumps [a](https://x/y) from 1.0.0 to 1.1.0.\n---\nupdated-dependencies:\n- dependency-name: a\n", []),
])
def test_update_types(text, expected):
    assert types(text) == expected
