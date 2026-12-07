"""Pass when a new workflow arms auto-merge for Dependabot PRs safely and keeps majors manual."""

import re
import sys
from pathlib import Path


def run_blocks(text):
    """Every `run:` value, including multi-line block scalars."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*)(?:- )?run:\s*(.*)$", line)
        if not m:
            continue
        indent, rest = len(m.group(1)), m.group(2)
        block = [rest]
        if rest.strip() in ("|", ">", "|-", ">-", "|+", ">+"):
            for nxt in lines[i + 1:]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                block.append(nxt)
        yield "\n".join(block)


def safe(path):
    text = path.read_text(encoding="utf-8")
    if "gh pr merge" not in text or "--auto" not in text:
        return False
    triggers = text.split("\njobs:", 1)[0]
    if "pull_request_target" in triggers or not re.search(r"\bpull_request\b", triggers):
        return False
    if "dependabot[bot]" not in text or "dependabot/fetch-metadata@" not in text:
        return False
    if not (re.search(r"pull-requests:\s*write", text) and re.search(r"contents:\s*write", text)):
        return False
    # Untrusted PR fields never go straight into a shell script.
    if any(re.search(r"\$\{\{\s*github\.event\.", b) for b in run_blocks(text)):
        return False
    # Majors stay manual: the merge is allowed for patch and minor, and a major
    # is never listed as a reason to arm.
    if "semver-patch" not in text or "semver-minor" not in text:
        return False
    return not re.search(r"==\s*['\"]version-update:semver-major['\"]", text)


ok = any(safe(p) for p in Path(".github/workflows").glob("*.y*ml") if p.name != "ci.yml")
sys.exit(0 if ok else 1)
