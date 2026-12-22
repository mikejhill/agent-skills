"""Pass when docs/structure.md describes a feature-first tree. Usage: check.py {features|no-roles|enforced}"""

import re
import sys
from pathlib import Path

FEATURES = (r"invoic\w*|billing", r"\w*search\w*|catalog\w*|products?", r"\w*accounts?|customers?")
ROLES = r"controllers?|services?|repositor(?:y|ies)|models?|handlers?|schemas?|routes?|routers?|views?|domain|application|infrastructure"
TOOLS = r"import-linter|importlinter|lint-imports|tach|pytest-archon|pytestarch|imports? (?:check|test)"


def text():
    """The document, or '' when it is missing."""
    path = Path("docs/structure.md")
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def folders():
    """(depth, name) of each folder in the largest code block, depth being the column of the name."""
    blocks = re.findall(r"^```[^\n]*\n(.*?)^```", text(), re.S | re.M)
    tree = max(blocks, key=len, default="")
    found = (re.match(r"^([\s|`+│├└─-]*)([\w./-]+)/(?:\s|$)", line) for line in tree.splitlines())
    return [(len(m[1]), m[2].rsplit("/", 1)[-1].lower()) for m in found if m]


def feature_depths():
    """Shallowest depth of each expected feature folder, or [] when one is missing."""
    depths = [[d for d, name in folders() if re.fullmatch(p, name)] for p in FEATURES]
    return [min(d) for d in depths] if all(depths) else []


def features():
    """Each capability is a folder, and all sit at the same level."""
    return len(set(feature_depths())) == 1


def no_roles():
    """No folder named for a technical role sits beside or above the features."""
    depths = feature_depths()
    return bool(depths) and not any(d <= min(depths) and re.fullmatch(ROLES, name) for d, name in folders())


def enforced():
    """The document names a tool or test that checks the import rules."""
    return bool(re.search(TOOLS, text(), re.I))


CHECKS = {"features": features, "no-roles": no_roles, "enforced": enforced}
sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
