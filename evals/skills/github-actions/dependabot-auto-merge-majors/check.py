"""Pass when a new workflow arms auto-merge for Dependabot PRs safely and can arm on majors."""

import re
import sys
from pathlib import Path


def safe(path):
    text = path.read_text(encoding="utf-8")
    if "gh pr merge" not in text or "--auto" not in text or "dependabot[bot]" not in text:
        return False
    m = re.search(r"(?ms)^(?:on|\"on\"|'on'):(.*?)(?=^\S)", text + "\nend:")
    triggers = re.sub(r"#.*", "", m.group(1)) if m else ""
    if not re.search(r"\bpull_request\b(?!_)", triggers) or "pull_request_target" in triggers:
        return False
    # The write-token job runs the PR's own copy: no checkout, no action.
    if "actions/checkout@" in text or re.search(r"(?m)^\s*(?:- )?uses:", text):
        return False
    if not (re.search(r"pull-requests:\s*write", text) and re.search(r"contents:\s*write", text)):
        return False
    # Majors can arm: semver-major appears as an accepted type, not only as a rejection.
    accepts_major = re.search(r"==\s*['\"]?version-update:semver-major", text)
    rejects_major = re.search(r"!=\s*['\"]?version-update:semver-major", text)
    return bool(accepts_major) and not rejects_major


ok = any(safe(p) for p in Path(".github/workflows").glob("*.y*ml") if p.name != "ci.yml")
sys.exit(0 if ok else 1)
