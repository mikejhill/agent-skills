"""Read-only view of one coordinator's workers for a display, on Windows, Linux, and macOS.

Displays poll this, so it never creates, upgrades, or locks a board. It reads boards of every released schema as they are.
"""
from contextlib import closing
from pathlib import Path, PureWindowsPath
import sqlite3

from . import board

FIELDS = ("name", "role", "status", "checkpoint", "updated", "harness", "backend", "model", "pr", "address", "branch")
TEXT_LIMITS = (20_000, 5_000, 1_000, 200)  # Per role or checkpoint. One long report cannot flood a display.
# Claude Code gives a mod the first 4 MiB of an answer, and JSON takes up to 12 bytes for a character.
TEXT_BUDGET = 300_000
SHORTENED = "\n[Shortened]"
RESOLVED_LIMIT = 50
# Retired was the name of Resolved before workers could be reopened.
HIDDEN = ("Resolved", "Retired")


def workers(session, resolved=False):
    """The board this session coordinates, or board: None. Unreadable boards are named, since one could be the match."""
    matches, unreadable = [], []
    for path in sorted(board.home().glob("*/board.sqlite3")):
        if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
            continue
        try:
            with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=1)) as db:
                db.row_factory = sqlite3.Row
                db.execute("BEGIN")  # One snapshot: the owner, workers, and messages belong together.
                if db.execute("SELECT 1 FROM owner WHERE session=?", (session,)).fetchone():
                    matches.append((path.parent.name, *read(db)))
        except sqlite3.Error:
            unreadable.append(path.parent.name)
    # A session can own several projects. The one that changed last is the one in use.
    matches.sort(key=lambda match: match[1][0]["updated"] if match[1] else "", reverse=True)
    result = {"board": show(*matches[0], resolved) if matches else None}
    if len(matches) > 1:
        result["other_projects"] = [match[0] for match in matches[1:]]
    if unreadable:
        result["unreadable"] = unreadable
    return result


def read(db):
    """Only the rows. An open read keeps the coordinator from writing, so everything slower waits until it is closed."""
    present = {row["name"] for row in db.execute("PRAGMA table_info(workers)")}
    columns = ",".join(name if name in present else f"NULL AS {name}" for name in (*FIELDS, "workspace"))
    rows = [dict(row) for row in db.execute(f"SELECT {columns} FROM workers ORDER BY updated DESC,name")]
    return rows, dict(db.execute(f"SELECT worker,count(*) FROM messages WHERE {board.HELD} GROUP BY worker").fetchall())


def show(project, rows, undelivered, resolved):
    hidden = [row for row in rows if row["status"] in HIDDEN]
    shown = [row for row in rows if row["status"] not in HIDDEN] + (hidden[:RESOLVED_LIMIT] if resolved else [])
    shorten(shown)
    groups = [{"key": key, "workers": [entry(row, undelivered, True) for row in rows if row["status"] in states]}
              for key, states in board.GROUPS]
    result = {"project": project, "groups": groups, "resolved": len(hidden), "stale_days": board.STALE_DAYS}
    if resolved:
        result["resolved_workers"] = [entry(row, undelivered, False) for row in hidden[:RESOLVED_LIMIT]]
    return result


def shorten(rows):
    """Cut long texts, and cut them more when there are many, so that the whole answer stays within TEXT_BUDGET."""
    for limit in TEXT_LIMITS:
        for row in rows:
            for name in ("role", "checkpoint"):
                if len(row[name] or "") > limit + len(SHORTENED):
                    row[name] = row[name][:limit] + SHORTENED
        if sum(len(row["role"] or "") + len(row["checkpoint"] or "") for row in rows) <= TEXT_BUDGET:
            return


def entry(row, undelivered, is_open):
    # The board stores a branch when a worker is resolved. A reopened worker can have moved on from it.
    found = {**row, "branch": (branch(row["workspace"]) if is_open else None) or row["branch"],
             "undelivered": undelivered.get(row["name"], 0)}
    del found["workspace"]
    return found


def branch(workspace):
    """The checked-out branch of a workspace, read from its files because a display cannot start Git for every worker."""
    try:
        if remote(workspace):
            return None
        git = Path(workspace) / ".git"
        if git.is_file():
            git = Path(workspace) / git.read_text(encoding="utf-8").removeprefix("gitdir:").strip()
            if remote(git):
                return None
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
    except (OSError, TypeError, UnicodeDecodeError):
        return None
    return head.removeprefix("ref: refs/heads/") if head.startswith("ref: refs/heads/") else None


def remote(path):
    """Whether Windows would look for this path on another machine, which a display must never wait for."""
    return PureWindowsPath(path).drive.startswith("\\\\")
