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
    # Every step that arms auto-merge is conditional, and its condition is (or reads the
    # output of a step that is) the decision accepting semver-major next to patch and minor.
    all_steps = steps(text)
    arming = [s for s in all_steps if re.search(r"gh pr merge\b(?![^\n]*--disable-auto)[^\n]*--auto", s)]
    return bool(arming) and all(accepts_major(s, all_steps) for s in arming)


def steps(text):
    body = text.split("steps:", 1)[-1]
    return re.split(r"\n\s*- (?=[\w-]+:)", body)


def deciding(block):
    """The decision names all three update types and does not single majors out for rejection."""
    return (all(k in block for k in ("semver-patch", "semver-minor", "semver-major"))
            and not re.search(r"!=\s*['\"]?version-update:semver-major", block))


def accepts_major(step, all_steps):
    cond = "\n".join(re.findall(r"(?ms)^\s*if:.*?(?=^\s*(?:run|env|with|uses|name|id):)", step))
    if not cond:
        return False
    if deciding(cond):
        return True
    for ref in re.findall(r"steps\.([\w-]+)\.outputs", cond):
        for other in all_steps:
            if re.search(r"(?m)^\s*id:\s*" + re.escape(ref) + r"\s*$", other) and deciding(other):
                return True
    return False


ok = any(safe(p) for p in Path(".github/workflows").glob("*.y*ml") if p.name != "ci.yml")
sys.exit(0 if ok else 1)
