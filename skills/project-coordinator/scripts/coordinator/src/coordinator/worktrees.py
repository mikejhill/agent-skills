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


def common_dir(workspace):
    """The Git directory a worktree commits into, which sandboxes must also allow writing."""
    try:
        return Path(git(workspace, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    except (ValueError, OSError):
        return None


def inside(path, parent):
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def in_repository(path):
    """True when the nearest existing ancestor of path belongs to any Git repository."""
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    try:
        git(probe, "rev-parse", "--show-toplevel")
        return True
    except (ValueError, OSError):
        return False


def project_roots(roots):
    """Registered coordinator roots, minus the home directory and its parents, which hold everything."""
    home = Path.home().resolve()
    return [p for p in (Path(r).resolve() for r in roots) if not inside(home, p)]


def create(root, repo, worker, project, branch=None, base=None, cached=False, roots=()):
    top = Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
    if not re.fullmatch("[a-z][a-z0-9-]{0,47}", worker):
        raise ValueError("Use the worker slug.")
    path = (root / project / top.name / worker).resolve()
    if path.exists():
        raise ValueError("Worktree path already exists. Reuse it or pick another worker slug.")
    if inside(path, top) or in_repository(path) or any(inside(path, r) for r in project_roots(roots)):
        raise ValueError("Worktrees must live outside every repository and project root. Choose another worktree root.")
    branch = branch or f"{project}/{worker}"
    if git(repo, "branch", "--list", branch):
        raise ValueError("Branch already exists. Pass --branch for another name.")
    base = base or default_base(top)
    if base.startswith("origin/"):
        try:
            # Name the destination: a single-branch clone would otherwise leave origin/<branch> stale.
            name = base.split("/", 1)[1]
            git(top, "fetch", "--quiet", "origin", f"+refs/heads/{name}:refs/remotes/origin/{name}")
        except ValueError as exc:
            if not cached:
                raise ValueError(f"Could not fetch {base}: {exc}. Fix access, or pass --cached-base to branch "
                                 "from the local copy.") from None
    path.parent.mkdir(parents=True, exist_ok=True)
    git(top, "worktree", "add", "-b", branch, str(path), base)
    return {"workspace": str(path), "branch": branch, "base": base, "repository": str(top),
            "remove": f'git -C "{top}" worktree remove "{path}"'}
