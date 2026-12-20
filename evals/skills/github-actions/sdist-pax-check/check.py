"""Pass when the build job inspects the sdist's tar format after building and before handing files to publishing.

A static check: some `run` step after `uv build` and before the upload step in
the `build` job, or in a job that `publish-pypi` needs, must look at the
archive's tar headers (for example Python `tarfile`, header magic `ustar`, or
pax records). Exit 75 means PyYAML is missing.
"""

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required: python -m pip install pyyaml")
    sys.exit(75)

INSPECTS = re.compile(r"tarfile|ustar|pax|PAX_FORMAT|GNU", re.IGNORECASE)


def load():
    """Parse the release workflow, or return {} when it is missing or invalid."""
    try:
        return yaml.safe_load(Path(".github/workflows/release.yml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def build_checked(steps):
    """True when a run step between the build and the upload inspects tar headers."""
    built = False
    for step in steps:
        run = str(step.get("run", "")) if isinstance(step, dict) else ""
        uses = str(step.get("uses", "")) if isinstance(step, dict) else ""
        if "uv build" in run:
            built = True
            continue
        if uses.startswith("actions/upload-artifact"):
            return False
        if built and INSPECTS.search(run):
            return True
    return False


jobs = load().get("jobs", {}) or {}
publish = jobs.get("publish-pypi", {}) or {}
needs = publish.get("needs", [])
needs = [needs] if isinstance(needs, str) else needs or []
ok = any(build_checked((jobs.get(name) or {}).get("steps", []) or []) for name in needs)
if not ok:
    # A dedicated job between build and publish also counts.
    for name in needs:
        steps = (jobs.get(name) or {}).get("steps", []) or []
        if name != "build" and any(INSPECTS.search(str(s.get("run", ""))) for s in steps if isinstance(s, dict)):
            ok = True
sys.exit(0 if ok else 1)
