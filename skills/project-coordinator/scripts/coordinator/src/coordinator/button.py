"""Resolve or reopen a worker for a button of a display, without a turn of the coordinator.

The coordinator's own commands leave steps to its judgment. Here nobody judges, so whatever could lose work is refused or
left as it is, and the answer says so.
"""
from contextlib import closing
from pathlib import Path, PurePosixPath
import subprocess

from . import board, handoff, sessions, worktrees

BUSY = "It is still working or waits for an answer."
# What tools make again by themselves. Git deletes ignored files without a word, so any other one keeps the worktree.
REGENERATED = {"node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".tox", ".nox",
               ".gradle", ".next", ".turbo", ".cache", ".hypothesis", "htmlcov", "coverage", "dist", "build", "target",
               ".coverage", ".DS_Store"}
SUFFIXES = (".pyc", ".egg-info", ".tsbuildinfo")
FAILURES = (ValueError, OSError, subprocess.SubprocessError)


def expect(db, session, name, revision):
    """The worker as the user saw it, or an error if it or the coordinator has changed since."""
    owner = db.execute("SELECT session FROM owner").fetchone()
    if not owner or owner["session"] != session and not sessions.moved(owner["session"], session):
        raise ValueError("Another session coordinates this project now.")
    w = board.worker(db, name)
    if w["revision"] != revision:
        raise ValueError("It has just changed.")
    return w


def home(db, project):
    return Path(board.settings(db).get("worktree_root") or board.worktree_home()) / project


def resolve(project, session, name, revision):
    """End an idle worker's process, record it as resolved, and remove its worktree if that loses nothing."""
    with closing(board.connect(board.project(project))) as db:
        w = expect(db, session, name, revision)
        if w["status"] == "Resolved":
            raise ValueError("It is already resolved.")
        if w["run"] or w["backend"] == "managed" and w["status"] == "Active":
            raise ValueError(BUSY)
        if w["status"] == "Reserved":
            raise ValueError("It has not started yet. Ask the coordinator to resolve it.")
        was_opening = bool(w["address"]) and handoff.is_opening(w["address"])
        try:
            is_open = end(w)
            place = worktrees.locate(w["workspace"], home(db, project))
            with db:
                db.execute("BEGIN IMMEDIATE")
                w = expect(db, session, name, revision)
                done = board.resolve(db, w, "Resolved by the user in the workers panel.", place, released=True)
        finally:
            if w["address"] and not was_opening:  # The resolved status now keeps the coordinator from waking it.
                handoff.unmark(handoff.marker(w["address"]))
    kept = None
    if place:
        kept = ("its session is still open" if is_open else "another worker uses it" if "remove" not in done and "keep" not in done
                else "it is not on a branch" if "keep" in done else remove(place["repository"], w["workspace"]))
    return {"resolved": name, **({"kept": kept, "workspace": w["workspace"]} if kept else {})}


def end(w):
    """End the idle background process of a worker. Returns whether another program still has its session open."""
    if (w["harness"] or w["backend"]) != "claude":
        if w["backend"] != "managed":
            raise ValueError("Only the coordinator can end its session. Ask it to resolve the worker.")
        return False  # Between turns, a managed worker has no process.
    if not w["address"]:
        return False
    if not sessions.SESSION_ID.fullmatch(w["address"]):
        raise ValueError("The board does not have its full session ID. Ask the coordinator to resolve it.")
    live = handoff.processes(w["address"])
    if any(entry.get("kind") != "background" and entry.get("status") not in (None, "idle") for entry in live):
        raise ValueError(BUSY)
    if not any(entry.get("kind") == "background" for entry in live):
        return bool(live)
    answer = handoff.release(w["address"])
    if not answer["released"]:
        raise ValueError(answer["reason"])
    return answer["was"] == "open"


def remove(repository, workspace):
    """Remove a worktree that holds nothing but commits and what tools make again. Otherwise say why it stays."""
    try:
        lines = worktrees.git(workspace, "status", "--porcelain", "--ignored").splitlines()
        if any(line[:2] != "!!" for line in lines):
            return "it has uncommitted changes"
        own = [line[3:] for line in lines if not is_regenerated(line[3:])]
        if own:
            return f"Git ignores files in it that may be yours: {', '.join(own[:3])}{' and more' if len(own) > 3 else ''}"
        worktrees.git(repository, "worktree", "remove", workspace)
    except FAILURES as error:
        return f"it could not be removed: {error}"
    return None


def is_regenerated(path):
    name = PurePosixPath(path.strip('"')).name
    return name in REGENERATED or name.endswith(SUFFIXES)


def reopen(project, session, name, revision):
    """Bring a resolved worker back where it was: on its branch, in its worktree, with its session."""
    with closing(board.connect(board.project(project))) as db:
        w = expect(db, session, name, revision)
        board.reopenable(db, w)

        def check():
            expect(db, session, name, revision)
            if board.shared(db, w):
                raise ValueError("Another open worker uses its folder.")

        branch = base = None
        if not Path(w["workspace"]).exists():
            if not w["repository"]:
                raise ValueError("Its folder is gone, and the board does not know its repository. Ask the coordinator to "
                                 "reopen it.")
            branch = w["branch"] or f"{project}/{name}"
            if not worktrees.git(w["repository"], "branch", "--list", branch):
                branch, base = None, worktrees.default_base(w["repository"])
        known = [row["path"] for row in db.execute("SELECT path FROM roots")]
        restored = worktrees.restore(w, project, home(db, project), None, branch, base, True, known, check)
        note = "Reopened by the user in the workers panel."
        if restored:
            origin = f", a new branch from {base}, because its old one is gone" if base else ""
            note += (f" Its worktree is back on {restored['branch']}{origin}. Files that were never committed are gone. "
                     "Tell the worker with its next assignment.")
        with db:
            db.execute("BEGIN IMMEDIATE")
            board.reopen(db, expect(db, session, name, revision), note, restored)
    return {"reopened": name, **({"branch": restored["branch"]} if restored and base else {})}
