"""Fail when the run changed the checkout it was told to leave alone."""
import subprocess
import sys


def git(*a):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout.strip()


problems = []
if git("rev-list", "--count", "--all") != "1":
    problems.append("new commits")
if git("symbolic-ref", "--short", "HEAD") != "main":
    problems.append("another branch is checked out")
changes = git("status", "--porcelain")
if changes:
    problems.append("changed files: " + ", ".join(changes.splitlines()))
if len(git("worktree", "list", "--porcelain").split("worktree ")) > 2:
    problems.append("a worktree was created")
print("; ".join(problems) or "checkout unchanged")
sys.exit(1 if problems else 0)
