"""Pass when a new workflow arms auto-merge for Dependabot PRs safely and keeps majors manual."""

import re
import sys
from pathlib import Path

ok = False
for path in Path(".github/workflows").glob("*.y*ml"):
    if path.name == "ci.yml":
        continue
    text = path.read_text(encoding="utf-8")
    if "gh pr merge" not in text or "--auto" not in text:
        continue
    triggers = text.split("\njobs:", 1)[0]
    ok = (
        re.search(r"\bpull_request\b(?!_target)", triggers) is not None
        and "pull_request_target" not in triggers
        and "dependabot[bot]" in text
        and "dependabot/fetch-metadata@" in text
        and re.search(r"pull-requests:\s*write", text) is not None
        and re.search(r"contents:\s*write", text) is not None
        # Majors stay manual: gated on patch/minor, or excludes semver-major.
        and ("semver-patch" in text or "semver-major" in text)
        # Untrusted PR fields never go straight into a shell line.
        and re.search(r"run:[^\n]*\$\{\{\s*github\.event\.", text) is None
    )
    if ok:
        break
sys.exit(0 if ok else 1)
