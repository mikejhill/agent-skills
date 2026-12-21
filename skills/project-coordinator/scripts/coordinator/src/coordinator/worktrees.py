"""Create one checked-out worktree per writing worker, outside every project root."""
from pathlib import Path
import re
import subprocess

from .adapters import binary


def git(repo, *args):
    result = subprocess.run([binary("git"), "-C", str(repo), *args], stdin=subprocess.DEVNULL,
                            capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    if result.returncode:
        raise ValueError(f"git {args[0]} failed: {result.stderr.strip()[:300]}")
    return result.stdout.strip()


def default_base(repo):
    try:
        return git(repo, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    except ValueError:
        return "HEAD"


def create(root, repo, worker, project, branch=None, base=None):
    top = Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
    if not re.fullmatch("[a-z][a-z0-9-]{0,47}", worker):
        raise ValueError("Use the worker slug.")
    path = root / project / top.name / worker
    if path.exists():
        raise ValueError("Worktree path already exists. Reuse it or pick another worker slug.")
    branch = branch or f"{project}/{worker}"
    if git(repo, "branch", "--list", branch):
        raise ValueError("Branch already exists. Pass --branch for another name.")
    base = base or default_base(top)
    if base.startswith("origin/"):
        try:
            git(top, "fetch", "--quiet", "origin", base.split("/", 1)[1])
        except ValueError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    git(top, "worktree", "add", "-b", branch, str(path), base)
    return {"workspace": str(path), "branch": branch, "base": base, "repository": str(top),
            "remove": f'git -C "{top}" worktree remove "{path}"'}
