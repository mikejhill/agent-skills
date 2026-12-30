"""Tell whether Claude Code would stop a new worker to ask about workspace trust, and settle it where the user said so.

Only the user decides what is trusted: by accepting the prompt, or by naming folders whose workspaces are trusted.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from . import adapters, worktrees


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


def above_home(path):
    return worktrees.inside(Path.home().resolve(), path)


def folders(value):
    """Check the folders a user names. Home or anything above it would trust every download and clone."""
    for folder in value:
        if not Path(folder).is_absolute() or above_home(Path(folder).resolve()):
            raise ValueError("Name absolute folders below the home directory, not the home directory or one above it.")
    # Links are followed now, so the user's yes stays with the folder it was given for.
    return json.dumps(list(dict.fromkeys(str(Path(folder).resolve()) for folder in value)))


def named(settings):
    """The saved folders, without any that a link has since moved elsewhere."""
    return [folder for folder in json.loads(settings.get("trust_folders") or "[]")
            if same(Path(folder).resolve()) == same(folder) and not above_home(Path(folder).resolve())]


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


def linked(workspace, allowed):
    """The top of a linked worktree strictly below one of the folders, or None.

    A main checkout or a plain folder there never counts: that would reach further than the workers' own copies.
    """
    path = Path(workspace).resolve()
    if not worktrees.common_dir(path):
        return None
    own, shared = worktrees.git(path, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir").splitlines()
    if Path(own).resolve() == Path(shared).resolve():
        return None
    path = Path(worktrees.git(path, "rev-parse", "--show-toplevel")).resolve()
    below = any(path != Path(f).resolve() and worktrees.inside(path, Path(f).resolve()) for f in allowed)
    return path if below else None


def grant(workspace, allowed, current=lambda: True):
    """Trust this one linked worktree if it lies below a folder the user named. False leaves the question to the user.

    current is asked last, after any wait for the lock, and tells whether the worker is still to be started.
    """
    path = linked(workspace, allowed)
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
            if not current():
                return False
            os.replace(fresh, target)
        finally:
            fresh.unlink(missing_ok=True)
    return True


def first(workspace, allowed=(), root=None, current=lambda: True):
    """What the coordinator must settle before it creates a native Claude Code worker, or nothing.

    root is the folder that holds the coordinator's worktrees, which it offers to trust as a whole.
    """
    folder = missing(workspace)
    if not folder:
        return {}
    offer = False
    try:
        if grant(workspace, allowed, current) and not missing(workspace):
            return {}
        if root and linked(workspace, [root]) and not linked(workspace, allowed):
            folders([root])  # Never offer what config would refuse.
            offer = f"config --user --trust-folder {adapters.quoted(str(root))}"
    except (ValueError, OSError, TypeError, AttributeError, subprocess.TimeoutExpired):
        pass  # The user can still accept the prompt.
    profile = os.environ.get("CLAUDE_CONFIG_DIR")
    profile = f" with CLAUDE_CONFIG_DIR set to {profile}, as in this session" if profile else ""
    # Accepting in the workspace itself saves the trust where Claude Code looks for it, whatever the layout.
    accept = (f"run claude in {workspace} in their own terminal, or open that folder in VS Code and start Claude Code "
              f"there{profile}, and accept the prompt. Claude Code saves this for {folder}, which the repository's "
              "worktrees share, so it is normally needed only once per repository")
    choice = (f"Ask the user to choose. Either you trust every Git worktree under {root} that you start a worker in, "
              f"from now on and once for this computer: only after they say yes, run {offer}. "
              f"Or they decide for this repository alone: they {accept}." if offer else f"Ask the user to {accept}.")
    return {"trust_first": (
        f"Claude Code has no saved trust for {folder}, so a worker there would stop at its trust prompt. Do not create "
        f"it yet. {choice} Tell them that a trusted repository can run its own hooks and commands without asking. Never "
        "accept the prompt, edit the trust record, or save that setting without their yes, and do not use a managed "
        "worker to get around it. The worker stays Reserved until then, so name it when you report what waits on the "
        "user. When they answered, run brief again with the same assignment, --memory, and --reply, and create the worker with the command it then returns.")}
