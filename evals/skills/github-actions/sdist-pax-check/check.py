"""Pass when the release inspects the sdist's tar headers after building it and before publishing.

A static check of placement. It passes when either:
- in the `build` job (or another job `publish-pypi` needs), a `run` step at or
  after the one that runs `uv build`, and before any `actions/upload-artifact`
  step, inspects tar headers (in a step that builds, only the text after the
  build command counts); or
- a job that `publish-pypi` needs, itself needs the building job, downloads
  the artifact with `actions/download-artifact`, and inspects tar headers in a
  later `run` step.
"Inspects" means the step's text, or a repository script it names, mentions
Python `tarfile`, the `ustar` magic, or pax records. Whether the check is correct is left to the LLM grader. Exit 75
means PyYAML is missing.
"""

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required: python -m pip install pyyaml")
    sys.exit(75)

INSPECTS = re.compile(r"tarfile|ustar|\bpax\b|PAX_FORMAT", re.IGNORECASE)


def load():
    """Parse the release workflow, or return {} when it is missing or invalid."""
    try:
        return yaml.safe_load(Path(".github/workflows/release.yml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}


def steps_of(job):
    """Steps of a job as dicts."""
    return [step for step in (job or {}).get("steps", []) or [] if isinstance(step, dict)]


def needs_of(job):
    """Names a job needs, as a list."""
    needs = (job or {}).get("needs", [])
    return [needs] if isinstance(needs, str) else list(needs or [])


def inspects(run):
    """True when run text, or a repository script it names, inspects tar headers."""
    if INSPECTS.search(run):
        return True
    for token in re.findall(r"[\w./-]+\.(?:py|sh|ps1)\b", run):
        path = Path(token)
        if not path.is_absolute() and ".." not in path.parts and path.is_file():
            if INSPECTS.search(path.read_text(encoding="utf-8", errors="replace")):
                return True
    return False


def checks_after_build(steps):
    """True when tar headers are inspected after `uv build` and before the upload."""
    built = False
    for step in steps:
        run = str(step.get("run", ""))
        if str(step.get("uses", "")).startswith("actions/upload-artifact"):
            return False
        if "uv build" in run:
            built = True
            run = run[run.rindex("uv build"):]
        if built and inspects(run):
            return True
    return False


def builds(job):
    """True when a job runs `uv build`."""
    return any("uv build" in str(step.get("run", "")) for step in steps_of(job))


def checks_downloaded(steps):
    """True when tar headers are inspected after downloading the artifact."""
    downloaded = False
    for step in steps:
        if str(step.get("uses", "")).startswith("actions/download-artifact"):
            downloaded = True
        elif downloaded and inspects(str(step.get("run", ""))):
            return True
    return False


jobs = load().get("jobs", {}) or {}
needed = needs_of(jobs.get("publish-pypi"))
ok = any(checks_after_build(steps_of(jobs.get(name))) for name in needed) or any(
    any(builds(jobs.get(dep)) for dep in needs_of(jobs.get(name))) and checks_downloaded(steps_of(jobs.get(name)))
    for name in needed
)
sys.exit(0 if ok else 1)
