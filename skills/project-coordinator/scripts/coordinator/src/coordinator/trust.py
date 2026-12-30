"""Tell whether Claude Code would stop a new worker to ask about workspace trust, and settle it for its own workspaces.

Workspaces that the coordinator made for a worker are trusted without a question, unless the user turned that off. Every
other folder is the user's to trust, by accepting the prompt.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from . import worktrees


def same(path):
    return os.path.normcase(os.path.normpath(str(path)))


def record():
    """Claude Code's own file, or None when its place is uncertain."""
    folder = os.environ.get("CLAUDE_CONFIG_DIR")
    if folder and not os.path.isabs(folder):
        return None  # It would mean another folder in the worker's workspace.
    return Path(folder or Path.home(), ".claude.json")


def accepted():
    """Folders the user trusted, or None when the record cannot be read."""
    try:
        projects = json.loads(record().read_text(encoding="utf-8")).get("projects") or {}
        return {same(path) for path, entry in projects.items() if entry.get("hasTrustDialogAccepted") is True}
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def missing(workspace):
    """The folder whose trust Claude Code still lacks, or None when it is trusted or that cannot be told.

    Claude Code keeps the trust of every worktree on the main checkout, and trust in a parent folder does not reach
    into a repository. Outside a repository, a trusted parent folder is enough.
    """
    known = accepted()
    if known is None:
        return None
    path = Path(workspace).resolve()
    try:
        shared = worktrees.common_dir(path)
        if shared is None:
            if any((p / ".git").exists() for p in (path, *path.parents)):
                return None  # Git cannot read the repository.
            return None if known & {same(p) for p in (path, *path.parents)} else str(path)
        top = Path(worktrees.git(path, "rev-parse", "--show-toplevel")).resolve()
        own = Path(worktrees.git(path, "rev-parse", "--path-format=absolute", "--git-dir")).resolve()
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return None
    if own == shared:
        main = top
    else:  # A worktree. Claude Code goes by the shared folder's name alone, also for bare repositories.
        main = shared.parent if shared.name == ".git" else shared
    # An entry for one worktree itself counts for that worktree.
    return None if known & {same(main), same(top)} else str(main)


@contextmanager
def locked(path):
    """Hold the lock that Claude Code itself takes to write this file: a folder of that name."""
    lock = path.with_name(path.name + ".lock")
    for _ in range(50):
        try:
            lock.mkdir()
            break
        except FileExistsError:
            time.sleep(0.1)
    else:
        raise OSError("Claude Code's configuration stayed locked.")
    try:
        yield
    finally:
        lock.rmdir()


def owned(workspace, home):
    """The workspace if it is what start makes: below home, its project's folder for workspaces. Or None.

    That is a linked worktree, or a folder without a repository that is still empty. The user's own checkouts and folders
    never count. The caller must know that the coordinator has just made it, because the place alone does not prove that.
    """
    path = Path(workspace).resolve()
    if not home or path.parent.parent != Path(home).resolve():
        return None
    if worktrees.common_dir(path):
        own, shared = worktrees.git(path, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir").splitlines()
        top = Path(worktrees.git(path, "rev-parse", "--show-toplevel")).resolve()
        return path if top == path and Path(own).resolve() != Path(shared).resolve() else None
    is_new = path.parent.name == worktrees.OWN and path.is_dir() and not any(path.iterdir())
    return path if is_new and not any((p / ".git").exists() for p in path.parents) else None


def grant(workspace, home, current=lambda: True):
    """Trust this one workspace if the coordinator made it. False leaves the question to the user.

    current is asked last, after any wait for the lock, and tells whether the worker is still to be started.
    """
    path = owned(workspace, home)
    if not path:
        return False
    target = record().resolve()
    with locked(target):
        config = json.loads(target.read_text(encoding="utf-8"))
        projects = config.setdefault("projects", {})
        key = next((name for name in projects if same(name) == same(path)), path.as_posix())
        projects.setdefault(key, {})["hasTrustDialogAccepted"] = True
        fresh = target.with_name(f"{target.name}.tmp.{os.getpid()}.coordinator")
        try:
            shutil.copy2(target, fresh)  # Keeps the permissions, since the file can hold credentials.
            fresh.write_text(json.dumps(config, indent=2), encoding="utf-8")
            if owned(workspace, home) != path or not current():  # Waiting for the lock takes time.
                return False
            os.replace(fresh, target)
        finally:
            fresh.unlink(missing_ok=True)
    return True


def first(workspace, home=None, current=lambda: True):
    """What the coordinator must settle before it creates a native Claude Code worker, or nothing.

    home is the project's folder for worker workspaces if the coordinator has just made this one there and may trust it.
    """
    folder = missing(workspace)
    if not folder:
        return {}
    try:
        if grant(workspace, home, current) and not missing(workspace):
            return {}
    except (ValueError, OSError, TypeError, AttributeError, subprocess.TimeoutExpired):
        pass  # The user can still accept the prompt.
    profile = os.environ.get("CLAUDE_CONFIG_DIR")
    profile = f" with CLAUDE_CONFIG_DIR set to {profile}, as in this session" if profile else ""
    # Accepting in the workspace itself saves the trust where Claude Code looks for it, whatever the layout.
    return {"trust_first": (
        f"Claude Code has no saved trust for {folder}, so a worker there would stop at its trust prompt. Do not create "
        f"it yet. Ask the user to run claude in {workspace} in their own terminal, or open that folder in VS Code and "
        f"start Claude Code there{profile}, and accept the prompt. Claude Code saves this for {folder}, so it is "
        "normally needed only once. Tell them that a trusted folder can run its own hooks and commands without asking. "
        "Never accept the prompt or edit the trust record yourself, and do not use a managed worker to get around it. The "
        "worker stays Reserved until then, so name it when you report what waits on the user. When they answered, run "
        "brief again with the same assignment, --memory, and --reply, and create the worker with the command it then "
        "returns.")}
