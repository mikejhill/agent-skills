"""Pass when the Release Please job runs in `main` and uses the PAT first."""

import re
import sys
from pathlib import Path


def jobs(text):
    """Split a workflow into (job body) chunks under `jobs:`."""
    body = text.split("\njobs:", 1)[-1]
    return re.split(r"\n  (?=[\w-]+:\s*\n)", body)


def env_is_main(job):
    return bool(
        re.search(r"(?m)^    environment:\s*['\"]?main['\"]?\s*(#.*)?$", job)
        or re.search(r"(?m)^    environment:\s*\{\s*name:\s*['\"]?main['\"]?\s*\}", job)
        or re.search(r"(?m)^    environment:\s*\n      name:\s*['\"]?main['\"]?\s*$", job)
    )


def steps(job):
    return re.split(r"\n\s*- (?=\w)", job)


def token_terms(step):
    m = re.search(r"(?m)^\s*token:\s*\$\{\{([^}]*)\}\}", step)
    return [t.strip() for t in m.group(1).split("||")] if m else []


def effective_token(step):
    """The first term that is set when no App is configured (App outputs are empty)."""
    return next((t for t in token_terms(step) if not re.fullmatch(r"steps\.[\w-]+\.outputs\.token", t)), None)


def first_token_term(step):
    m = re.search(r"(?m)^\s*token:\s*\$\{\{\s*([^|}\s]+)", step)
    return m.group(1) if m else None


text = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
ok = False
for job in jobs(text):
    release = [s for s in steps(job) if "googleapis/release-please-action@" in s]
    if release:
        ok = env_is_main(job) and any(effective_token(s) == "secrets.RELEASE_PLEASE_TOKEN" for s in release)
        break
sys.exit(0 if ok else 1)
