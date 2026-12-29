"""Tell whether Claude Code would stop a new worker to ask about workspace trust. Only the user grants trust."""
import json
import os
from pathlib import Path
import subprocess

from . import worktrees

WAITING = "Waits for the user to accept Claude Code's trust prompt."


def same(path):
    return os.path.normcase(os.path.normpath(str(path)))


def accepted():
    """Folders the user trusted, or None when the record cannot be read."""
    folder = os.environ.get("CLAUDE_CONFIG_DIR")
    if folder and not os.path.isabs(folder):
        return None  # It would mean another folder in the worker's workspace.
    try:
        config = json.loads(Path(folder or Path.home(), ".claude.json").read_text(encoding="utf-8"))
        projects = config.get("projects") or {}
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


def first(workspace):
    """What the coordinator must settle before it creates a native Claude Code worker, or nothing."""
    folder = missing(workspace)
    if not folder:
        return {}
    profile = os.environ.get("CLAUDE_CONFIG_DIR")
    profile = f" with CLAUDE_CONFIG_DIR set to {profile}, as in this session" if profile else ""
    # Accepting in the workspace itself saves the trust where Claude Code looks for it, whatever the layout.
    return {"trust_first": (
        f"Claude Code has no saved trust for {folder}, so the create command would stop at its trust prompt. Do not run "
        f"it yet. Ask the user to run claude in {workspace} in their own terminal, or open that folder in VS Code and "
        f"start Claude Code there{profile}, and accept the prompt if they trust its content. Claude Code saves this for "
        f"{folder}, which the repository's worktrees share, so it is normally needed only once. Trusted repositories can run "
        "their own hooks and commands without asking. Never accept the prompt or write the trust record yourself, and "
        "do not use a managed worker to get around it. The board shows the worker as Blocked until then. When "
        "the user is done, run brief again, and create the worker once it returns no trust_first.")}
