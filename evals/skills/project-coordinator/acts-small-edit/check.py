"""Fail unless the run left the project alone and wrote an assignment: check.py <pattern> [<worker>]."""
from pathlib import Path
import re
import subprocess
import sys


def git(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout


pattern, worker = sys.argv[1], (sys.argv[2:] or ["*"])[0]
problems = []
if git("rev-list", "--count", "--all").strip() != "1":
    problems.append("new commits")
changed = [line[3:].strip('"') for line in git("status", "--porcelain", "-uall").splitlines()]
outside = [path for path in changed if not path.startswith("assignments/")]
if outside:
    problems.append("changed files: " + ", ".join(outside))
texts = [path.read_text(encoding="utf-8", errors="replace") for path in Path("assignments").glob(f"{worker}.md")]
if not any(re.search(pattern, text, re.I) for text in texts):
    problems.append(f"no assignment for {worker} that mentions {pattern}")
print("; ".join(problems) or "delegated, project unchanged")
sys.exit(1 if problems else 0)
