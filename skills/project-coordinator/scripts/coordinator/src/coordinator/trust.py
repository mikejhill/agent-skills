"""Tell whether Claude Code would stop a new worker to ask about workspace trust. Only the user grants trust."""
import json
import os
from pathlib import Path

from . import worktrees


def same(path):
    return os.path.normcase(os.path.normpath(str(path)))


def accepted():
    """Folders the user trusted, or None when the record cannot be read."""
    folder = os.environ.get("CLAUDE_CONFIG_DIR")
    try:
        config = json.loads(Path(folder or Path.home(), ".claude.json").read_text(encoding="utf-8"))
        projects = config.get("projects") or {}
        return {same(path) for path, entry in projects.items() if entry.get("hasTrustDialogAccepted") is True}
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def missing(workspace):
    """The folder the user still has to trust, or None when it is trusted or that cannot be told.

    Claude Code keeps the trust of every worktree on the main checkout, and trust in a parent folder does not reach
    into a repository. Outside a repository, a trusted parent folder is enough.
    """
    known = accepted()
    if known is None:
        return None
    path = Path(workspace).resolve()
    shared = worktrees.common_dir(path)
    if shared is None:
        if any((p / ".git").exists() for p in (path, *path.parents)):
            return None  # Git cannot read the repository, so its main checkout is unknown.
        return None if known & {same(p) for p in (path, *path.parents)} else str(path)
    try:
        top = Path(worktrees.git(path, "rev-parse", "--show-toplevel")).resolve()
        bare = worktrees.git(shared, "rev-parse", "--is-bare-repository") == "true"
        own = Path(worktrees.git(path, "rev-parse", "--path-format=absolute", "--git-dir")).resolve()
    except (ValueError, OSError):
        return None
    if bare:
        return None  # No main checkout exists.
    if shared.name == ".git":
        main = shared.parent
    elif own == shared:
        main = top  # A submodule, or a repository whose Git directory is elsewhere.
    else:
        return None  # A worktree of one of those: the main checkout is unknown.
    # Older entries for one worktree still count for that worktree.
    return None if known & {same(main), same(top)} else str(main)


def first(workspace):
    """What the coordinator must settle before it creates a native Claude Code worker, or nothing."""
    folder = missing(workspace)
    if not folder:
        return {}
    profile = os.environ.get("CLAUDE_CONFIG_DIR")
    profile = f" with CLAUDE_CONFIG_DIR set to {profile}, as in this session" if profile else ""
    return {"trust_first": (
        f"Claude Code has no saved trust for {folder}, so the create command would stop at its trust prompt. Do not run "
        f"it yet. Ask the user to run claude in {folder} in their own terminal, or open that folder in VS Code and start "
        f"Claude Code there{profile}, and accept the prompt if they trust its content. This is needed once: it covers every "
        "worktree of that repository. Trusted repositories can run their own hooks and commands without asking. Never "
        "accept the prompt or write the trust record yourself, and do not use a managed worker to get around it. When "
        "the user is done, run brief again.")}
