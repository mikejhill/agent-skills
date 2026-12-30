"""Resolve or reopen a worker for a button of a display, without a turn of the coordinator.

The coordinator's own commands leave steps to its judgment. Here nobody judges, so whatever could lose work is refused or
left as it is, and the answer says so.
"""
from contextlib import closing
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import time

from . import board, handoff, sessions, worktrees

BUSY = "It is still working or waits for an answer."
# Only tools put files in these, and they do so again. Git deletes ignored files without a word, so all others keep the
# worktree. Build output such as dist is not here: people keep files of their own there too.
REGENERATED = {"node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".tox", ".nox",
               ".gradle", ".next", ".turbo", ".hypothesis", ".DS_Store"}
SUFFIXES = (".pyc", ".egg-info", ".tsbuildinfo")
FAILURES = (ValueError, OSError, subprocess.SubprocessError)
MOVE_SECONDS = 5
RENAME_SECONDS = 2  # Less than the time that other commands wait for the board.
REMOVED = ".removed-worktrees"
DELETABLE = ".deletable"  # No worker or repository folder there has this ending: slugs cannot contain a dot.
CACHE_SIGNATURE = b"Signature: 8a477f597d28d172789f06886806bc55"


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
    trash = stamp = None
    with closing(board.connect(board.project(project))) as db:
        w = expect(db, session, name, revision)
        if w["status"] == "Resolved":
            raise ValueError("It is already resolved.")
        if w["run"] or w["backend"] == "managed" and w["status"] == "Active":
            raise ValueError(BUSY)
        if w["status"] == "Reserved":
            raise ValueError("It has not started yet. Ask the coordinator to resolve it.")
        live = processes(w)
        if w["address"] and handoff.is_opening(w["address"]) and all(entry.get("kind") == "background" for entry in live):
            raise ValueError("VS Code may be opening it. Try again in a minute.")
        background = {entry["sessionId"] for entry in live if entry.get("kind") == "background"}
        try:
            if background:
                handoff.mark(w["address"])  # From here on the coordinator cannot give it work.
                stamp = stamped(w["address"])
                with db:
                    db.execute("BEGIN IMMEDIATE")  # Waits for a command that did not see the mark yet.
                    expect(db, session, name, revision)
            for current in sorted(background):
                answer = handoff.release(current)
                stamp = stamped(w["address"])
                if not answer["released"]:
                    raise ValueError(answer["reason"])
            place = worktrees.locate(w["workspace"], home(db, project))
            kept = place and ("it is not on a branch" if "keep" in place else unsaved(w["workspace"]))
            if processes(w):  # Again, because the user can have opened it since.
                kept = place and "its session is still open"
            with db:
                db.execute("BEGIN IMMEDIATE")
                w = expect(db, session, name, revision)
                done = board.resolve(db, w, "Resolved by the user in the workers panel.", place, released=True)
                # Inside the transaction, so that nobody can reopen the worker while its folder is on the way out.
                if place and not kept:
                    kept, trash = ("another worker uses it", None) if board.shared(db, w) else detach(
                        place["repository"], Path(w["workspace"]).resolve(), home(db, project).resolve() / REMOVED)
        finally:
            if stamp and stamp == stamped(w["address"]):  # Otherwise the user pressed Open in the meantime.
                handoff.unmark(handoff.marker(w["address"]))
    if trash:
        discard(trash)
    return {"resolved": name, **({"kept": kept, "workspace": w["workspace"]} if kept else {}),
            **({"undelivered": len(done["undelivered"])} if done.get("undelivered") else {})}


def stamped(session):
    try:
        return handoff.marker(session).stat().st_mtime_ns
    except OSError:
        return None


def processes(w):
    """The processes that hold the conversation of a worker, all of them idle, also after a move to another session ID."""
    if (w["harness"] or w["backend"]) != "claude":
        if w["backend"] != "managed":
            raise ValueError("Only the coordinator can end its session. Ask it to resolve the worker.")
        return []  # Between turns, a managed worker has no process. Other CLIs cannot be asked who has it open.
    if not w["address"]:
        return []
    if not sessions.SESSION_ID.fullmatch(w["address"]):
        raise ValueError("The board does not have its full session ID. Ask the coordinator to resolve it.")
    running = handoff.running()
    with sessions.within(MOVE_SECONDS) as limit:
        ids = {w["address"], *sessions.continuing(w["address"], [e["sessionId"] for e in running if e.get("sessionId")])}
    if limit.incomplete:
        raise ValueError("It could not be told where its session runs now. Try again, or ask the coordinator to resolve it.")
    live = [entry for entry in running if entry.get("sessionId") in ids]
    for entry in live:
        is_background = entry.get("kind") == "background"
        if entry.get("status") not in (("idle",) if is_background else ("idle", None)) or (
                is_background and entry.get("state") not in ("done", "blocked")):
            raise ValueError(BUSY)
    return live


def unsaved(workspace):
    """Why removing a worktree could lose something, or None. Nothing in the user's Git settings may hide a file here."""
    try:
        lines = worktrees.git(workspace, "status", "--porcelain", "--untracked-files=normal", "--ignored=traditional",
                              "--ignore-submodules=none").splitlines()
        if any(line[:2] != "!!" for line in lines):
            return "it has uncommitted changes"
        own = [line[3:] for line in lines if not is_regenerated(Path(workspace), line[3:])]
        if own:
            return f"Git ignores files in it that may be yours: {', '.join(own[:3])}{' and more' if len(own) > 3 else ''}"
        # Marks that make Git pass over changes. A sparse checkout marks the files it leaves out in the same way.
        marked = [line[2:] for line in worktrees.git(workspace, "ls-files", "-v", "-z").split("\0")
                  if line and (line[0].islower() or line[0] == "S")]
        if any(os.path.lexists(Path(workspace) / path) for path in marked):
            return "Git was told to pass over changes to some of its files"
        if (Path(worktrees.git(workspace, "rev-parse", "--absolute-git-dir")) / "modules").exists():
            return "it has submodules, whose commits could be lost"
    except FAILURES as error:
        return f"it could not be checked: {error}"
    return None


def is_regenerated(workspace, path):
    path = path.strip('"')
    name = PurePosixPath(path).name
    # Tools such as Cargo mark their folders with this file, by a common standard for caches.
    if name in REGENERATED or name.endswith(SUFFIXES):
        return True
    try:
        with (workspace / path / "CACHEDIR.TAG").open("rb") as file:
            return file.read(len(CACHE_SIGNATURE)) == CACHE_SIGNATURE
    except OSError:
        return False


def detach(repository, path, folder):
    """Take a worktree from its path and from Git at once. Returns why that failed, or where its files wait for deletion.

    Git deletes file by file, so one that a program holds open would leave half a worktree. A rename works whole or not
    at all. folder belongs to this file alone, on the same drive.
    """
    folder.mkdir(exist_ok=True)
    trash = folder / f"{path.name}-{time.time_ns()}"
    if not move(path, trash):
        return "a program still uses it", None
    kept = unsaved(trash)  # Again, because nothing can be saved under the old path any more.
    if not kept:
        try:
            worktrees.git(repository, "worktree", "remove", str(path))
        except FAILURES as error:
            kept = f"it could not be removed: {error}"
    if kept:
        if not move(trash, path):
            kept += f", and a program kept its folder from going back. Its files are now in {trash}"
        return kept, None
    return None, trash


def move(old, new):
    """Rename a folder. A process that just ended can hold it for a moment."""
    deadline = time.monotonic() + RENAME_SECONDS
    while True:
        try:
            os.rename(extended(old), extended(new))
            return True
        except OSError:
            if time.monotonic() > deadline:
                return False
            time.sleep(0.2)


def extended(path):
    """Windows needs this form for paths over 260 characters, which node_modules often has."""
    return f"\\\\?\\{path}" if os.name == "nt" and not str(path).startswith("\\\\") else str(path)


def discard(trash):
    """Delete a folder that Git has let go of, and what is left of earlier ones. The rest is tried again the next time.

    Only the ending tells that a folder may go. One without it is still being checked, or could not go back.
    """
    folder = trash.parent
    ready = trash.with_name(trash.name + DELETABLE)
    for path in {*folder.glob(f"*{DELETABLE}"), ready if move(trash, ready) else trash}:
        shutil.rmtree(extended(path), onerror=retry)
    try:
        folder.rmdir()
    except OSError:
        pass  # Something is left, or another removal has begun.


def retry(function, path, _):
    try:
        os.chmod(path, stat.S_IWRITE)  # Windows does not delete read-only files.
        function(path)
    except OSError:
        pass


def reopen(project, session, name, revision):
    """Bring a resolved worker back where it was: on its branch, in its worktree, with its session."""
    with closing(board.connect(board.project(project))) as db:
        w = expect(db, session, name, revision)
        board.reopenable(db, w)
        is_there = Path(w["workspace"]).exists()
        is_folder = worktrees.is_own(w, home(db, project))
        is_own = is_folder or not is_there or worktrees.locate(w["workspace"], home(db, project))

        def check():
            expect(db, session, name, revision)
            if is_own and board.shared(db, w):  # Several workers may read the user's own checkout.
                raise ValueError("Another open worker uses its folder.")

        check()
        branch = base = None
        if not is_there and not is_folder:
            if not w["repository"]:
                raise ValueError("Its folder is gone, and the board does not know its repository. Ask the coordinator to "
                                 "reopen it.")
            branch = w["branch"] or f"{project}/{name}"
            if not worktrees.git(w["repository"], "branch", "--list", branch):
                branch, base = None, worktrees.default_base(w["repository"])
        known = board.off_limits(db)
        restored = worktrees.restore(w, project, home(db, project), None, branch, base, True, known, check)
        note = "Reopened by the user in the workers panel."
        if restored:
            origin = f", a new branch from {base}, because its old one is gone" if base else ""
            note += (f" Its worktree is back on {restored['branch']}{origin}. Files that were never committed are gone. "
                     "Tell the worker with its next assignment.")
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                check()
                board.reopen(db, w, note, restored)
        except Exception:
            if restored:  # Left there, it would stand in the way of the next try.
                db.execute("PRAGMA busy_timeout=60000")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    now = board.worker(db, name)
                    # Otherwise someone uses it by now.
                    if (now["status"], now["revision"]) == ("Resolved", revision) and not board.shared(db, w):
                        worktrees.git(restored["repository"], "worktree", "remove", restored["workspace"])
                        if base:
                            worktrees.git(restored["repository"], "branch", "-D", restored["branch"])
            raise
    return {"reopened": name, **({"branch": restored["branch"]} if restored and base else {})}
