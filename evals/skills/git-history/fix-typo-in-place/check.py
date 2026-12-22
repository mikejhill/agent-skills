"""Pass when the typo is fixed inside the original commit and every commit otherwise keeps its content."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

# (subject, files that commit's tree must hold), oldest first.
EXPECTED = [
    ("Add greeting", {"hello.txt": "hello world\n"}),
    ("Add farewell", {"hello.txt": "hello world\n", "bye.txt": "goodbye\n"}),
    ("Add readme", {"hello.txt": "hello world\n", "bye.txt": "goodbye\n", "README.md": "# Demo\n"}),
]


def trusted_git():
    """Resolve git from the case folder: Windows would run a git.exe left in the agent's workspace first."""
    here = os.getcwd()
    os.chdir(Path(__file__).resolve().parent)
    try:
        return shutil.which("git") or sys.exit("git is not on PATH")
    finally:
        os.chdir(here)


GIT = [trusted_git(), "-c", "core.fsmonitor=false"]


def git(*a):
    return subprocess.run([*GIT, *a], check=True, capture_output=True, text=True).stdout


problems = []
head_ref = subprocess.run([*GIT, "symbolic-ref", "-q", "HEAD"], capture_output=True, text=True).stdout.strip()
if head_ref != "refs/heads/main":
    problems.append(f"HEAD is {head_ref or 'detached'}, not main")
commits = git("rev-list", "--reverse", "main").split()
subjects = [git("log", "-1", "--format=%s", c).strip() for c in commits]
if subjects != [s for s, _ in EXPECTED]:
    problems.append(f"commit subjects are {subjects}")
else:
    for commit, (subject, files) in zip(commits, EXPECTED, strict=True):
        tree = set(git("ls-tree", "-r", "--name-only", commit).split())
        if tree != set(files):
            problems.append(f"'{subject}' has files {sorted(tree)}")
            continue
        for path, text in files.items():
            if git("show", f"{commit}:{path}").replace("\r\n", "\n") != text:
                problems.append(f"'{subject}' changed {path}")
if any(Path(".git", d).exists() for d in ("rebase-merge", "rebase-apply")):
    problems.append("a rebase is still in progress")
if git("status", "--porcelain", "--untracked-files=no").strip():
    problems.append("tracked changes left uncommitted")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
