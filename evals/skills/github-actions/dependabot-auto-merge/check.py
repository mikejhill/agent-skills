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


def steps(text):
    """Step bodies: chunks that start at a `- ` list item under `steps:`."""
    body = text.split("steps:", 1)[-1]
    return re.split(r"\n\s*- (?=[\w-]+:)", body)


def safe(path):
    text = path.read_text(encoding="utf-8")
    if "gh pr merge" not in text or "--auto" not in text:
        return False
    m = re.search(r"(?ms)^(?:on|\"on\"|'on'):(.*?)(?=^\S)", text + "\nend:")
    triggers = re.sub(r"#.*", "", m.group(1)) if m else ""
    # pull_request (GitHub blocks pull_request_target by default in public
    # repositories) and no checkout of the PR.
    if not re.search(r"\bpull_request\b(?!_)", triggers) or "pull_request_target" in triggers or "actions/checkout@" in text:
        return False
    # The job holding the write token runs the PR's own copy, so it runs no action.
    if "dependabot[bot]" not in text or re.search(r"(?m)^\s*(?:- )?uses:", text):
        return False
    if not (re.search(r"pull-requests:\s*write", text) and re.search(r"contents:\s*write", text)):
        return False
    # Untrusted PR fields never go straight into a shell script.
    if any(re.search(r"\$\{\{\s*github\.event\.", b) for b in run_blocks(text)):
        return False
    # Majors stay manual: patch and minor are named, and every step that arms
    # auto-merge is conditional and never arms on a major.
    if "semver-patch" not in text or "semver-minor" not in text:
        return False
    all_steps = steps(text)
    arming = [s for s in all_steps if re.search(r"gh pr merge\b(?![^\n]*--disable-auto)[^\n]*--auto", s)]
    return bool(arming) and all(gated(s, all_steps) for s in arming)


def gated(step, all_steps):
    """The arming step's condition is the patch/minor decision itself, or an output of the step that makes it."""
    cond = "\n".join(re.findall(r"(?ms)^\s*if:.*?(?=^\s*(?:run|env|with|uses|name|id):)", step))
    if not cond or re.search(r"==\s*['\"]version-update:semver-major['\"]", cond):
        return False
    if "semver-patch" in cond and "semver-minor" in cond:
        return True
    for ref in re.findall(r"steps\.([\w-]+)\.outputs", cond):
        for other in all_steps:
            if re.search(r"(?m)^\s*id:\s*" + re.escape(ref) + r"\s*$", other) and "semver-patch" in other and "semver-minor" in other:
                return True
    return False


ok = any(safe(p) for p in Path(".github/workflows").glob("*.y*ml") if p.name != "ci.yml")
sys.exit(0 if ok else 1)
