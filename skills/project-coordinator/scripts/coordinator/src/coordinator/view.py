"""Read-only view of one coordinator's workers for a display, on Windows, Linux, and macOS.

Displays poll this, so it never creates, upgrades, or locks a board. It reads boards of every released schema as they are.
"""
from contextlib import closing
from pathlib import Path
import sqlite3

from . import board

FIELDS = ("name", "role", "status", "checkpoint", "updated", "harness", "backend", "model", "pr", "address", "branch")
TEXT_LIMIT = 20_000  # Per role or checkpoint, so that one long report cannot flood a display.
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
                if db.execute("SELECT 1 FROM owner WHERE session=?", (session,)).fetchone():
                    matches.append(read(db, path.parent.name, resolved))
        except sqlite3.Error:
            unreadable.append(path.parent.name)
    # A session can own several projects. The one that changed last is the one in use.
    matches.sort(key=lambda match: match["changed"] or "", reverse=True)
    result = {"board": matches[0] if matches else None}
    if len(matches) > 1:
        result["other_projects"] = [match["project"] for match in matches[1:]]
    if unreadable:
        result["unreadable"] = unreadable
    return result


def read(db, project, resolved):
    with db:
        db.execute("BEGIN")  # One snapshot: workers and messages change together.
        present = {row["name"] for row in db.execute("PRAGMA table_info(workers)")}
        columns = ",".join(name if name in present else f"NULL AS {name}" for name in (*FIELDS, "workspace"))
        rows = [dict(row) for row in db.execute(f"SELECT {columns} FROM workers ORDER BY updated DESC,name")]
        undelivered = dict(db.execute(f"SELECT worker,count(*) FROM messages WHERE {board.HELD} GROUP BY worker").fetchall())
    changed = rows[0]["updated"] if rows else None
    hidden = [row for row in rows if row["status"] in HIDDEN]
    groups = [{"key": key, "workers": [entry(row, undelivered, key) for row in rows if row["status"] in states]}
              for key, states in board.GROUPS]
    result = {"project": project, "changed": changed, "groups": groups, "resolved": len(hidden)}
    if resolved:
        result["resolved_workers"] = [entry(row, undelivered) for row in hidden[:RESOLVED_LIMIT]]
    return result


def entry(row, undelivered, group=None):
    # The board stores a branch only once a worker is resolved, so an open worker's comes from its worktree.
    found = {**row, "branch": row["branch"] or (branch(row["workspace"]) if group else None),
             "undelivered": undelivered.get(row["name"], 0)}
    del found["workspace"]
    for name in ("role", "checkpoint"):
        if len(found[name] or "") > TEXT_LIMIT:
            found[name] = found[name][:TEXT_LIMIT] + "\n[Shortened]"
    if group == "idle" and board.age_days(row["updated"]) >= board.STALE_DAYS:
        found["stale"] = True
    return found


def branch(workspace):
    """The checked-out branch of a workspace, read from its files because a display cannot start Git for every worker."""
    try:
        git = Path(workspace) / ".git"
        if git.is_file():
            git = Path(workspace) / git.read_text(encoding="utf-8").removeprefix("gitdir:").strip()
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
    except (OSError, TypeError, UnicodeDecodeError):
        return None
    return head.removeprefix("ref: refs/heads/") if head.startswith("ref: refs/heads/") else None
