"""Tell whether Claude Code would stop a new worker to ask about workspace trust, and settle it for its own workspaces.

Workspaces that the coordinator made for a worker are trusted without a question, unless the user turned that off. Every
other folder is the user's to trust: the coordinator asks, and saves a yes for that folder alone. All of this is about native
Claude Code workers. Codex and Copilot never refuse a folder that a worker runs in, so nobody is asked for theirs.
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


def owned(w, home):
    """The worker's workspace if it is still what start made for it below home, its project's folder for workspaces. Or None.

    That is a worktree of the recorded repository, or a folder that is still empty. The board says which, because a folder's
    place alone does not prove who made it.
    """
    path = Path(w["workspace"])
    if not home or not w["made"] or path.resolve() != path or path.parent.parent != Path(home).resolve():
        return None
    shared = worktrees.common_dir(path)
    if w["made"] == "folder":
        return path if not shared and path.is_dir() and not any(path.iterdir()) else None
    top, own = worktrees.git(path, "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-dir").splitlines()
    is_same = shared == worktrees.common_dir(w["repository"]) != Path(own).resolve()
    return path if is_same and Path(top).resolve() == path else None


def grant(w, home, current=lambda: True):
    """Trust this one workspace if the coordinator made it. False leaves the question to the user.

    current is asked last, after any wait for the lock, and tells whether the worker is still to be started.
    """
    path = owned(w, home)
    return bool(path) and save(path, lambda: owned(w, home) and current())


def save(path, still=lambda: True):
    """Mark one folder as trusted, as Claude Code does when the user accepts its prompt."""
    target = record().resolve()
    with locked(target):
        config = json.loads(target.read_text(encoding="utf-8"))
        projects = config.setdefault("projects", {})
        key = next((name for name in projects if same(name) == same(path)), Path(path).as_posix())
        projects.setdefault(key, {})["hasTrustDialogAccepted"] = True
        fresh = target.with_name(f"{target.name}.tmp.{os.getpid()}.coordinator")
        try:
            shutil.copy2(target, fresh)  # Keeps the permissions, since the file can hold credentials.
            fresh.write_text(json.dumps(config, indent=2), encoding="utf-8")
            if not still():  # Waiting for the lock takes time.
                return False
            os.replace(fresh, target)
        finally:
            fresh.unlink(missing_ok=True)
    return True


def by_hand(workspace):
    """How the user accepts the prompt themselves, for when the helper cannot save their answer."""
    profile = os.environ.get("CLAUDE_CONFIG_DIR")
    profile = f" with CLAUDE_CONFIG_DIR set to {profile}, as in this session" if profile else ""
    return (f"Ask the user to run claude in {workspace} in their own terminal, or to open that folder in VS Code and start "
            f"Claude Code there{profile}, and to accept the prompt. Then run brief again.")


def accept(w, folder, current):
    """Save the user's yes to one folder. The folder comes from the question, so a yes never reaches another one."""
    lacking = missing(w["workspace"])
    if not lacking:
        raise ValueError(f"The helper finds no missing trust for this worker. If Claude Code still refuses: "
                         f"{by_hand(w['workspace'])}")
    if same(folder) != same(lacking):
        raise ValueError(f"The user was asked about {folder}, but the worker needs trust for {lacking}. Ask again.")
    if worktrees.inside(Path.home().resolve(), Path(lacking).resolve()):
        raise ValueError(f"{lacking} holds everything the user has, so do not trust it as a whole. Start the worker in "
                         "a folder of its own.")
    try:
        done = save(lacking, lambda: current() and missing(w["workspace"]) == lacking) and not missing(w["workspace"])
    except (ValueError, OSError, TypeError, AttributeError):
        done = False
    if not done:
        raise ValueError(f"The answer could not be saved. {by_hand(w['workspace'])}")


# What Claude Code runs or starts from a folder that it trusts.
ACTIVE = (".claude/settings.json", ".claude/settings.local.json", ".mcp.json")


def first(w, home=None, current=lambda: True):
    """What the coordinator must settle before it creates a native Claude Code worker, or nothing.

    home is the project's folder for worker workspaces, or None when the user turned automatic trust off.
    """
    workspace = w["workspace"]
    folder = missing(workspace)
    if not folder:
        return {}
    try:
        if grant(w, home, current) and not missing(workspace):
            return {}
    except (ValueError, OSError, TypeError, AttributeError, subprocess.TimeoutExpired):
        pass  # The user can still be asked.
    found = [name for name in ACTIVE if (Path(workspace) / name).is_file()]
    holds = f"It holds {', '.join(found)}, which can do so." if found else "It holds no such settings now."
    return {"trust_first": (
        f"Claude Code has no saved trust for {folder}, so it would refuse a worker there. Ask the user here, in this "
        "conversation and with your question tool if you have one, whether to trust that folder. Name it, and say that a "
        f"trusted folder can run its own hooks and commands without asking, now and in later sessions. {holds} Only after "
        f"their yes, run trust {w['name']} {adapters.quoted(folder)}. It saves the answer and returns the command that "
        "creates the worker. After a no, do not start the worker there, and do not use a managed worker to get around it. "
        "Go on with other work meanwhile, and name this worker when you report what waits on the user.")}
