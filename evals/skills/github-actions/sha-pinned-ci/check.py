"""Pass when every remote action and reusable workflow in the new workflows is pinned to a release commit.

A static check of the parsed workflows (block or flow style). Each remote
`uses:` must be `owner/repo[/path]@<40-hex SHA>` with a comment naming a full
release (`# vX.Y.Z`) on the same line, and that release tag must resolve, via
`git ls-remote`, to exactly that commit. Local (`./`, `$/`) and `docker://`
references are out of scope.
"""

import re
import subprocess
import sys
from pathlib import Path

import yaml

REMOTE = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(/[^@]*)?@(.+)$")
VERSION = re.compile(r"#\s*(v?\d+\.\d+\.\d+)(?![\w.-])")


def uses_values(doc):
    """Every `uses` value under jobs: job-level (reusable workflow) and step-level."""
    for job in (doc.get("jobs") or {}).values():
        if not isinstance(job, dict):
            continue
        if isinstance(job.get("uses"), str):
            yield job["uses"]
        for step in job.get("steps") or []:
            if isinstance(step, dict) and isinstance(step.get("uses"), str):
                yield step["uses"]


def tag_commit(owner, repo, tag):
    out = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{owner}/{repo}", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
        capture_output=True, text=True, timeout=60,
    ).stdout
    refs = dict(reversed(line.split("\t")) for line in out.splitlines() if "\t" in line)
    return refs.get(f"refs/tags/{tag}^{{}}") or refs.get(f"refs/tags/{tag}")


def fail(msg):
    print(msg)
    sys.exit(1)


found = 0
for path in sorted(Path(".github/workflows").glob("*.y*ml")):
    text = path.read_text(encoding="utf-8")
    doc = yaml.safe_load(text) or {}
    lines = text.splitlines()
    for value in uses_values(doc):
        if value.startswith(("./", "$/", "docker://")):
            continue
        m = REMOTE.match(value)
        if not m:
            fail(f"{path}: unrecognized uses: {value}")
        owner, repo, _, ref = m.groups()
        found += 1
        if not re.fullmatch(r"[0-9a-f]{40}", ref):
            fail(f"{path}: not pinned to a full commit SHA: {value}")
        comments = [VERSION.search(line) for line in lines if value in line]
        versions = {c.group(1) for c in comments if c}
        if len(versions) != 1:
            fail(f"{path}: {value} needs one `# vX.Y.Z` release comment on its line")
        version = versions.pop()
        candidates = [version] if version.startswith("v") else [version, f"v{version}"]
        if not any(tag_commit(owner, repo, tag) == ref for tag in candidates):
            fail(f"{path}: {owner}/{repo} {version} does not resolve to {ref}")
sys.exit(0 if found else 1)
