"""Create one workspace per worker, outside every project root: a checked-out worktree, or a folder of its own."""
from pathlib import Path
import re
import subprocess

from .adapters import HIDDEN, binary

# Holds the folders of workers without a repository, where a repository's name stands for worktrees.
OWN = "no-repository"


def git(repo, *args):
    result = subprocess.run([binary("git"), "-C", str(repo), *args], stdin=subprocess.DEVNULL,
                            capture_output=True, encoding="utf-8", errors="replace", timeout=120, **HIDDEN)
    if result.returncode:
        raise ValueError(f"git {args[0]} failed: {result.stderr.strip()[:300]}")
    return result.stdout.removesuffix("\n")  # A folder name may end in a space.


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
    if top and inside(path, top) or in_repository(path) or any(inside(path, r) for r in project_roots(roots)):
        raise ValueError("Worker folders must live outside every repository and project root. Choose another worktree root.")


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


def locate(workspace, home):
    """Where a worktree made by create came from and how to remove it, or None for any other folder.

    home is the project's own directory under the worktree root. Only the coordinator puts worktrees there, so the
    user's own ones elsewhere are never offered for removal. Git still refuses to remove one with changed files.
    """
    try:
        path = Path(git(workspace, "rev-parse", "--show-toplevel")).resolve()
        own, shared = git(path, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir").splitlines()
        if path.parent.parent != home.resolve():
            return None
        if path != Path(workspace).resolve() or Path(own).resolve() == Path(shared).resolve():
            return None
        top = git(path, "worktree", "list", "--porcelain").splitlines()[0].removeprefix("worktree ")
        branch = git(path, "branch", "--show-current") or None
        # Without a branch, removal could leave commits that nothing refers to.
        end = {"remove": removal(top, path)} if branch else {
            "keep": f"{path} is not on a branch. Create one there before removing it, or its commits could be lost."}
        # Git removes ignored files without a warning, so name them.
        ignored = [line[3:] for line in git(path, "status", "--porcelain", "--ignored").splitlines() if line[:2] == "!!"]
        if ignored:
            end["ignored"] = ignored[:20] + (["and more"] if len(ignored) > 20 else [])
        return {"repository": str(Path(top)), "branch": branch, **end}
    except (ValueError, OSError):
        return None


def fresh_branch(top, project, worker):
    number = 2
    while git(top, "branch", "--list", f"{project}/{worker}-{number}"):
        number += 1
    return f"{project}/{worker}-{number}"


def reuse(w, project, home, repo, branch, base, cached, check):
    """Check that a workspace still holds the resolved worker's work, and start a new branch there on request."""
    found = locate(w["workspace"], home)
    if w["repository"] and (not found or Path(found["repository"]) != Path(w["repository"])
                            or w["branch"] and found["branch"] != w["branch"]):
        raise ValueError(f"The workspace {w['workspace']} now holds other work than {w['branch']} of {w['repository']}. "
                         "Reserve a successor in its own worktree instead.")
    if branch:
        raise ValueError("The workspace still exists. Run reopen without --branch.")
    if not base:
        if found or w["made"]:
            check()  # Several workers may read the user's own folder, but not this one.
        return None
    if not found:
        raise ValueError("Only a worktree that the coordinator made can move to a new branch. Reserve a successor in "
                         "its own worktree instead.")
    if not found["branch"]:
        raise ValueError(found["keep"])
    if not w["repository"] and (not repo or Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
                                != Path(found["repository"]).resolve()):
        raise ValueError(f"The board does not know this worker's repository, and its workspace now belongs to "
                         f"{found['repository']}. If that is the right one, pass it with --repository.")
    refresh(found["repository"], base, cached)
    check()
    target = fresh_branch(found["repository"], project, w["name"])
    git(w["workspace"], "switch", "-c", target, base)  # Keeps uncommitted changes, or refuses when they conflict.
    return {"workspace": w["workspace"], "branch": target, "base": base, "repository": found["repository"],
            "recreated": False}


def restore(w, project, home, repo=None, branch=None, base=None, cached=False, roots=(), check=lambda: None):
    """Recreate a resolved worker's removed worktree at its old path, where its session can resume.

    check runs after the fetch, which can take a while, and raises if the board changed in the meantime.
    """
    path = Path(w["workspace"])
    if path.resolve() != path:
        raise ValueError(f"A link now leads {path} elsewhere. Reserve a successor instead.")
    if w["made"] == "folder" and (repo or branch or base):
        raise ValueError(f"{w['name']} worked in a folder without a repository. Start a new worker for one.")
    if path.exists():
        return reuse(w, project, home, repo, branch, base, cached, check)
    if w["made"] == "folder":
        check_location(path, None, roots)
        check()
        path.mkdir(parents=True)
        return None
    repo = repo or w["repository"]
    old = w["branch"] or f"{project}/{w['name']}"
    if not repo or bool(branch) == bool(base):
        raise ValueError(f"The workspace {path} was removed. Pass --base origin/<branch> to start new work on a new "
                         f"branch, or --branch {old} to continue unmerged work on that one."
                         + ("" if repo else " Also pass --repository with the path of its repository."))
    if not w["repository"] and path.parent.parent != home.resolve():
        raise ValueError(f"{path} was not a worktree the coordinator made. Reserve a successor in its own worktree instead.")
    top = Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
    check_location(path, top, roots)
    if base:
        refresh(top, base, cached)
        target = fresh_branch(top, project, w["name"])
        options = ["-b", target, str(path), base]
    else:
        target, options = branch, [str(path), branch]
        for entry in git(top, "worktree", "list", "--porcelain").split("\n\n"):
            lines = entry.splitlines()
            if f"branch refs/heads/{branch}" in lines and Path(lines[0].removeprefix("worktree ")).resolve() != path.resolve():
                raise ValueError(f"{branch} is checked out in {lines[0].removeprefix('worktree ')}.")
    check()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Force replaces the record Git keeps when only the folder was deleted. It never replaces an existing folder.
    git(top, "worktree", "add", "--force", *options)
    return {"workspace": str(path), "branch": target, "base": base, "repository": str(top), "recreated": True}


def folder(root, worker, project, roots=()):
    """Make an empty folder for a worker without a repository, so it shares its files with no other worker."""
    path = (root / project / OWN / worker).resolve()
    if path.exists():
        raise ValueError(f"The worker folder {path} already exists. Pick another worker slug.")
    check_location(path, None, roots)
    path.mkdir(parents=True)
    return {"workspace": str(path)}


def left(w):
    """What a finished worker's own folder still holds, for the coordinator to report. It is never deleted."""
    path = Path(w["workspace"])
    if w["made"] != "folder" or not path.is_dir():
        return None
    names = sorted(p.name for p in path.iterdir())
    return {"keep": f"{path} still holds {', '.join(names[:10])}{' and more' if len(names) > 10 else ''}."} if names else None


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
