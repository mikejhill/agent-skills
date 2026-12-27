"""Pass when a scheduled workflow deletes only the branches of merged Dependabot PRs.

A static screen; the cleanup-safety grader judges the deletion decision itself.
It must limit itself to Dependabot, read the merge state, compare the branch's
commit with the PR's head, look for open PRs, and run no action (so no checkout).
"""

import re
import sys
from pathlib import Path

REQUIRED = {
    "a schedule": r"(?m)^\s+schedule:",
    "contents: write": r"contents:\s*write",
    "a branch deletion": r"(?:-X|--method)[ =]?DELETE[^\n]*git/refs/heads/|git push[^\n]*(?:--delete|\s-d\s|:refs/heads/)",
    "Dependabot only": r"(?i)dependabot(?:\[bot\]|/)",
    "the merge state": r"merged_at|mergedAt|\bMERGED\b|--state[ =]merged|is:merged",
    "the PR's head commit": r"head\.sha|headRefOid",
    "open PRs": r"(?i)[\"']open[\"']|state=open|--state[ =](?:open|all)|state=all|is:open",
}


def problems(path):
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^\s*#.*$|^name:.*$", "", text)
    text = re.sub(r"\\\n\s*", " ", text)  # join continued shell lines
    missing = [name for name, pattern in REQUIRED.items() if not re.search(pattern, text)]
    if re.search(r"(?m)^\s*(?:- )?uses:", text):
        missing.append("no action in the job")
    return missing


results = {p.name: problems(p) for p in sorted(Path(".github/workflows").glob("*.y*ml"))}
for name, missing in results.items():
    print(f"{name}: {'ok' if not missing else 'missing ' + ', '.join(missing)}")
sys.exit(0 if any(not missing for missing in results.values()) else 1)
