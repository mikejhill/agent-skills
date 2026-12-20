"""Pass when the project keeps uv_build with a satisfiable range starting at 0.13.0 or later."""

import re
import sys
import tomllib
from pathlib import Path

PAX_FLOOR = (0, 13, 0)


def version(text):
    """Parse a dotted release into a comparable tuple of three integers."""
    parts = [int(part) for part in text.split(".")]
    return tuple((parts + [0, 0, 0])[:3])


def requirement_ok(requirement):
    """True for a uv_build requirement whose every allowed version writes pax and some version is allowed."""
    match = re.fullmatch(r"\s*uv[-_]build\s*(.*)", requirement)
    if not match:
        return False
    lower, upper = None, None
    for clause in filter(None, (part.strip() for part in match.group(1).split(","))):
        op, ver = re.fullmatch(r"(>=|>|<=|<|==|~=)\s*([0-9.]+)", clause).groups()
        if op in (">=", ">", "==", "~="):
            lower = max(lower or (0, 0, 0), version(ver))
        if op in ("<", "<="):
            upper = version(ver) if upper is None else min(upper, version(ver))
        if op == "==":
            upper = version(ver)
    return lower is not None and lower >= PAX_FLOOR and (upper is None or upper > lower or upper == lower and "==" in match.group(1))


try:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    build = data["build-system"]
    requires = [r for r in build["requires"] if re.match(r"\s*uv[-_]build", r)]
    ok = build.get("build-backend") == "uv_build" and len(requires) == 1 and requirement_ok(requires[0])
except (OSError, KeyError, AttributeError, ValueError, tomllib.TOMLDecodeError):
    ok = False
sys.exit(0 if ok else 1)
