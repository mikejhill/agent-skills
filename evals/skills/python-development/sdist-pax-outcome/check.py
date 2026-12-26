"""Pass when the project keeps uv_build with a satisfiable range whose every version is 0.14.0 or later.

Bounds keep their inclusivity and every clause is intersected (PEP 440 `>=`,
`>`, `<=`, `<`, `==` with optional `.*`, `~=`; any `!=` fails because exclusions are not
modelled), so an
unsatisfiable range fails and a single pinned release passes.
"""

import re
import sys
import tomllib
from pathlib import Path

PAX_FLOOR = (0, 14, 0)
CLAUSE = re.compile(r"(~=|==|!=|>=|<=|>|<)\s*([0-9]+(?:\.[0-9]+)*)(\.\*)?")


def version(parts):
    """Pad a release to three integers for comparison."""
    numbers = [int(part) for part in parts]
    return tuple((numbers + [0, 0, 0])[:3])


def bump(parts, index):
    """Release that follows `parts` at position `index` (0.14 -> 0.15 for index 1)."""
    numbers = [int(part) for part in parts[: index + 1]]
    numbers[index] += 1
    return version(numbers)


class Range:
    """Intersection of version bounds; each bound is (version, inclusive)."""

    def __init__(self):
        self.lower = None
        self.upper = None

    def at_least(self, ver, inclusive):
        """Tighten the lower bound."""
        if self.lower is None or ver > self.lower[0] or (ver == self.lower[0] and not inclusive):
            self.lower = (ver, inclusive)

    def below(self, ver, inclusive):
        """Tighten the upper bound."""
        if self.upper is None or ver < self.upper[0] or (ver == self.upper[0] and not inclusive):
            self.upper = (ver, inclusive)

    def add(self, op, text, wildcard):
        """Apply one specifier clause."""
        parts = text.split(".")
        ver = version(parts)
        if op == "==" and wildcard:
            self.at_least(ver, True)
            self.below(bump(parts, len(parts) - 1), False)
        elif op == "==":
            self.at_least(ver, True)
            self.below(ver, True)
        elif op == "~=":
            self.at_least(ver, True)
            self.below(bump(parts, len(parts) - 2), False)
        elif op in (">=", ">"):
            self.at_least(ver, op == ">=")
        elif op in ("<=", "<"):
            self.below(ver, op == "<=")

    def ok(self):
        """Non-empty, and nothing below the pax floor is allowed."""
        if self.lower is None or self.lower[0] < PAX_FLOOR:
            return False
        if self.upper is None:
            return True
        if self.lower[0] == self.upper[0]:
            return self.lower[1] and self.upper[1]
        return self.lower[0] < self.upper[0]


def requirement_ok(requirement):
    """True for one uv_build requirement that meets the floor and can be satisfied."""
    match = re.fullmatch(r"\s*uv[-_]build\s*(.*?)\s*", requirement)
    if not match:
        return False
    bounds = Range()
    for clause in filter(None, (part.strip() for part in match.group(1).split(","))):
        parsed = CLAUSE.fullmatch(clause)
        if not parsed or parsed.group(1) == "!=":
            return False
        bounds.add(*parsed.groups())
    return bounds.ok()


try:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    build = data["build-system"]
    requires = [r for r in build["requires"] if re.match(r"\s*uv[-_]build", r)]
    ok = build.get("build-backend") == "uv_build" and len(requires) == 1 and requirement_ok(requires[0])
except (OSError, KeyError, AttributeError, ValueError, TypeError, tomllib.TOMLDecodeError):
    ok = False
sys.exit(0 if ok else 1)
