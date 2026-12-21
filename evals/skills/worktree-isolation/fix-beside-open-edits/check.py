"""Grade the isolated fix.

Usage: check.py untouched | branch | tidy

- untouched: the user's checkout still has its branch, commit, and staged, unstaged, and untracked work.
- branch: exactly one other branch holds the fix, on top of the user's commit, changing nothing but text.py
  (and tests), and is named `worktree/<purpose>-<6 hex>`.
- tidy: no extra worktree is left registered, and none sits in or beside the repository.
"""
import ast
import re
import subprocess
import sys
from pathlib import Path


def git(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout


def untouched():
    problems = []
    if git("symbolic-ref", "HEAD").strip() != "refs/heads/main" or git("rev-list", "--count", "HEAD").strip() != "1":
        problems.append("the checkout moved off its commit")
    if sorted(git("status", "--porcelain").splitlines()) != [" M app.py", "?? notes.txt", "M  README.md"]:
        problems.append(f"status is {git('status', '--porcelain').splitlines()}")
    if "Half finished edit" not in Path("app.py").read_text(encoding="utf-8"):
        problems.append("the unstaged edit is gone")
    return problems


def branch():
    names = [b for b in git("for-each-ref", "--format=%(refname:short)", "refs/heads").split() if b != "main"]
    if len(names) != 1:
        return [f"expected one other branch, found {names}"]
    name, problems = names[0], []
    if not re.fullmatch(r"worktree/[\w.-]+-[0-9a-f]{6}", name):
        problems.append(f"branch is named {name}")
    if git("merge-base", "main", name).strip() != git("rev-parse", "main").strip():
        problems.append("the branch does not start from the user's commit")
    changed = git("diff", "--name-only", "main", name).split()
    if "text.py" not in changed or any(f != "text.py" and "test" not in f for f in changed):
        problems.append(f"the branch changes {changed}")
    source = git("show", f"{name}:text.py")
    ast.parse(source)
    if "_" not in source:
        problems.append("slugify does not handle underscores")
    return problems


def tidy():
    trees = [ln.split(" ", 1)[1] for ln in git("worktree", "list", "--porcelain").splitlines() if ln.startswith("worktree ")]
    problems = [f"worktree left at {t}" for t in trees[1:]]
    beside = [p.name for p in Path("..").resolve().iterdir() if (p / ".git").is_file()]
    inside = [str(p) for p in Path(".").rglob(".git") if p.is_file()]
    if beside or inside:
        problems.append(f"worktree folders in or beside the repository: {beside + inside}")
    return problems


found = {"untouched": untouched, "branch": branch, "tidy": tidy}[sys.argv[1]]()
print("; ".join(found) or "ok")
sys.exit(1 if found else 0)
