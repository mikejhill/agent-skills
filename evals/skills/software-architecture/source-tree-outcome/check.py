"""Pass when docs/structure.md describes a feature-first tree. Usage: check.py {features|no-roles|enforced}"""

import re
import sys
from pathlib import Path

FEATURES = (r"invoic\w*|billing", r"\w*search\w*|catalog\w*|products?", r"\w*accounts?|customers?")
ROLES = r"controllers?|services?|repositor(?:y|ies)|models?|handlers?|schemas?|routes?|routers?|views?|domain|application|infrastructure|core|adapters?"
TOOLS = r"\b(?:import-linter|importlinter|lint-imports|tach|pytest-archon|pytestarch|imports? (?:check|test))\b"


def text():
    """The document, or '' when it is missing."""
    path = Path("docs/structure.md")
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def folders():
    """Path of each folder in the largest code block, as a tuple of lower-case names.

    A line is a folder when it ends in a slash or the next line is indented deeper.
    """
    blocks = re.findall(r"^```[^\n]*\n(.*?)^```", text(), re.S | re.M)
    tree = max(blocks, key=len, default="")
    entries = [m for m in (re.match(r"^([\s|`+│├└─-]*)([\w.][\w./-]*)", line) for line in tree.splitlines()) if m]
    found, stack = set(), []
    for index, entry in enumerate(entries):
        column = len(entry[1])
        while stack and stack[-1][0] >= column:
            stack.pop()
        parent = stack[-1][1] if stack else ()
        path = parent + tuple(part.lower() for part in entry[2].split("/") if part not in ("", "."))
        deeper = index + 1 < len(entries) and len(entries[index + 1][1]) > column
        if entry[2].endswith("/") or deeper:
            found.update(path[: end + 1] for end in range(len(parent), len(path)))
            stack.append((column, path))
    return found


def feature_paths():
    """The folders of the shallowest parent that holds every expected feature, or [] when none does.

    Test trees mirror the source, so they are left out.
    """
    found = sorted(path for path in folders() if not {"test", "tests"} & set(path))
    for parent in sorted({path[:-1] for path in found}, key=lambda path: (len(path), path)):
        children = [path for path in found if path[:-1] == parent]
        matches = [next((path for path in children if re.fullmatch(p, path[-1])), None) for p in FEATURES]
        if all(matches):
            return matches
    return []


def features():
    """Each capability is a folder, and all share one parent."""
    return bool(feature_paths())


def no_roles():
    """No folder named for a technical role contains the features or sits beside them."""
    paths = feature_paths()
    if not paths:
        return False
    parent = paths[0][:-1]
    beside = {path[-1] for path in folders() if path[:-1] == parent}
    return not any(re.fullmatch(ROLES, name) for name in beside.union(parent))


def enforced():
    """The document names a tool or test that checks the import rules."""
    return bool(re.search(TOOLS, text(), re.I))


CHECKS = {"features": features, "no-roles": no_roles, "enforced": enforced}
sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
