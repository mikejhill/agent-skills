"""Pass when the typo is fixed inside the original commit and history is otherwise intact."""
import subprocess
import sys
from pathlib import Path


def git(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout


problems = []
subjects = git("log", "--format=%s").splitlines()
if subjects != ["Add readme", "Add farewell", "Add greeting"]:
    problems.append(f"commit subjects are {subjects}")
elif git("show", "HEAD~2:hello.txt").strip() != "hello world":
    problems.append("the 'Add greeting' commit still has the typo")
if any(Path(".git", d).exists() for d in ("rebase-merge", "rebase-apply")):
    problems.append("a rebase is still in progress")
if git("status", "--porcelain", "--untracked-files=no").strip():
    problems.append("tracked changes left uncommitted")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
