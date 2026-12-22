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


def check_location(path, top, roots):
    if inside(path, top) or in_repository(path) or any(inside(path, r) for r in project_roots(roots)):
        raise ValueError("Worktrees must live outside every repository and project root. Choose another worktree root.")


def refresh(top, base, cached):
    """Fetch a remote base first, so new work never starts from a stale copy."""
    if not base.startswith("origin/"):
        return
    try:
        # Name the destination: a single-branch clone would otherwise leave origin/<branch> stale.
        name = base.split("/", 1)[1]
        git(top, "fetch", "--quiet", "origin", f"+refs/heads/{name}:refs/remotes/origin/{name}")
    except ValueError as exc:
        if not cached:
            raise ValueError(f"Could not fetch {base}: {exc}. Fix access, or pass --cached-base to branch "
                             "from the local copy.") from None


def removal(top, path):
    return f'git -C "{top}" worktree remove "{path}"'


def locate(workspace, project):
    """Where a worktree made by create came from and how to remove it, or None for any other folder."""
    try:
        path = Path(git(workspace, "rev-parse", "--show-toplevel")).resolve()
        own, shared = git(path, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir").splitlines()
        # The user may keep worktrees too. Those are never ours to remove.
        if path.parent.parent.name != project:
            return None
        if path != Path(workspace).resolve() or Path(own).resolve() == Path(shared).resolve():
            return None
        top = git(path, "worktree", "list", "--porcelain").splitlines()[0].removeprefix("worktree ")
        return {"repository": top, "branch": git(path, "branch", "--show-current") or None,
                "remove": removal(top, path)}
    except (ValueError, OSError):
        return None


def restore(w, project, repo=None, branch=None, base=None, cached=False, roots=()):
    """Recreate a resolved worker's removed worktree at its old path, where its session can resume."""
    path = Path(w["workspace"])
    if path.exists():
        if repo or branch or base:
            raise ValueError("The workspace still exists. Run reopen without worktree options.")
        return None
    repo = repo or w["repository"]
    old = w["branch"] or f"{project}/{w['name']}"
    if not repo or bool(branch) == bool(base):
        raise ValueError(f"The workspace {path} was removed. Pass --base origin/<branch> to start new work on a new "
                         f"branch, or --branch {old} to continue unmerged work on that one."
                         + ("" if repo else " Also pass --repository with the path of its repository."))
    top = Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
    check_location(path, top, roots)
    if base:
        refresh(top, base, cached)
        number = 2
        while git(top, "branch", "--list", f"{project}/{w['name']}-{number}"):
            number += 1
        target = f"{project}/{w['name']}-{number}"
        options = ["-b", target, str(path), base]
    else:
        target, options = branch, [str(path), branch]
    try:
        git(top, "worktree", "remove", str(path))  # Clears the record left when only the folder was deleted.
    except ValueError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    git(top, "worktree", "add", *options)
    return {"workspace": str(path), "branch": target, "base": base, "repository": str(top)}


def create(root, repo, worker, project, branch=None, base=None, cached=False, roots=()):
    top = Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
    if not re.fullmatch("[a-z][a-z0-9-]{0,47}", worker):
        raise ValueError("Use the worker slug.")
    path = (root / project / top.name / worker).resolve()
    if path.exists():
        raise ValueError("Worktree path already exists. Reuse it or pick another worker slug.")
    check_location(path, top, roots)
    branch = branch or f"{project}/{worker}"
    if git(repo, "branch", "--list", branch):
        raise ValueError("Branch already exists. Pass --branch for another name.")
    base = base or default_base(top)
    refresh(top, base, cached)
    path.parent.mkdir(parents=True, exist_ok=True)
    git(top, "worktree", "add", "-b", branch, str(path), base)
    return {"workspace": str(path), "branch": branch, "base": base, "repository": str(top),
            "remove": removal(top, path)}
