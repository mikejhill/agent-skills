"""Read-only view of one coordinator's workers for a display, on Windows, Linux, and macOS.

Displays poll this, so it never creates, upgrades, or locks a board. It reads boards of every released schema as they are.
"""
from contextlib import closing
from pathlib import Path, PureWindowsPath
import sqlite3
import stat

from . import board, sessions

FIELDS = ("name", "role", "status", "checkpoint", "updated", "harness", "backend", "model", "pr", "address", "branch")
TEXT_LIMITS = (20_000, 5_000, 1_000, 200)  # Per role or checkpoint. One long report cannot flood a display.
# Claude Code gives a mod the first 4 MiB of an answer, and JSON takes up to 12 bytes for a character.
TEXT_BUDGET = 300_000
SHORTENED = "\n[Shortened]"
RESOLVED_LIMIT = 50
# For following moved sessions. A display waits 15 seconds for the whole answer, which includes reading the boards.
MOVE_SECONDS = 5
# Retired was the name of Resolved before workers could be reopened.
HIDDEN = ("Resolved", "Retired")


def workers(session, resolved=False):
    """The board this session coordinates, or board: None. Unreadable boards are named, since one could be the match.

    With undecided, it could not be told whether this session continues an owner's conversation.
    """
    # Its own records name the sessions right before it, without reading a transcript.
    matches, unreadable, others = find([session, *sessions.ancestors(session)], resolved)
    undecided = False
    if not matches:
        earlier, undecided = owners_before(session, others)
        if earlier:
            # This session can have taken the board over in the meantime.
            matches, still, _ = find([session, *earlier], resolved)
            # A board that could not be read the first time can be a later owner's, so the caller has to look again.
            unreadable = sorted({*unreadable, *still})
    result = {"board": show(*matches[0][1:], resolved) if matches else None}
    if undecided and not matches:
        result["undecided"] = True
    if len(matches) > 1:
        result["other_projects"] = [match[1] for match in matches[1:]]
    if unreadable:
        result["unreadable"] = unreadable
    return result


def owners_before(session, owners):
    """The owners whose conversation this session continues, latest first, and whether some could be missing."""
    with sessions.within(MOVE_SECONDS) as limit:
        found = [owner for owner in owners if sessions.moved(owner, session)]
        if len(found) > 1:  # The latest of them is the one that the fewest others continue from.
            found = sorted(found, key=lambda owner: len(sessions.continuing(owner, found)))
        # After the time ran out, a later owner can be missing or in the wrong place. Another project must not be shown.
        return ([], True) if limit.stopped else (found, limit.incomplete)


def find(ids, resolved):
    """The boards of the first of these IDs that owns any, the unreadable boards, and all other owners, newest first."""
    matches, unreadable, others = [], [], {}
    home = board.home()
    # Not glob, is_file, or exists: they pass over a folder that cannot be opened as if nothing were there.
    for folder in sorted(home.iterdir()) if home.is_dir() else ():
        path = folder / "board.sqlite3"
        try:
            if folder.is_symlink() or not stat.S_ISREG(path.lstat().st_mode):
                continue
            if not board.private(folder):  # The coordinator refuses it too.
                continue
            changed = written(path)  # Before the board is opened, which can create an empty log.
            with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=1)) as db:
                db.row_factory = sqlite3.Row
                db.execute("BEGIN")  # One snapshot: the owner, workers, and messages belong together.
                owner = db.execute("SELECT session FROM owner").fetchone()
                if owner and owner["session"] in ids:
                    matches.append((ids.index(owner["session"]), changed, folder.name, *read(db, resolved)))
                elif owner and owner["session"]:
                    others[owner["session"]] = max(changed, others.get(owner["session"], 0))
        except (FileNotFoundError, NotADirectoryError):
            continue
        except (sqlite3.Error, OSError):
            unreadable.append(folder.name)
    first = min((match[0] for match in matches), default=0)
    # A session can own several projects. The one that changed last is the one in use.
    matches = sorted((match[1:] for match in matches if match[0] == first), key=lambda match: match[0], reverse=True)
    return matches, unreadable, sorted(others, key=others.get, reverse=True)


def read(db, resolved):
    """Only the rows. An open read keeps the coordinator from writing, so everything slower waits until it is closed."""
    present = {row["name"] for row in db.execute("PRAGMA table_info(workers)")}
    columns = ",".join(name if name in present else f"NULL AS {name}" for name in (*FIELDS, "workspace"))
    query = f"SELECT {columns} FROM workers WHERE status {{}} IN (?,?) ORDER BY updated DESC,name LIMIT ?"
    rows = [dict(row) for row in db.execute(query.format("NOT"), (*HIDDEN, -1))]
    hidden = [dict(row) for row in db.execute(query.format(""), (*HIDDEN, RESOLVED_LIMIT if resolved else 0))]
    count = db.execute("SELECT count(*) FROM workers WHERE status IN (?,?)", HIDDEN).fetchone()[0]
    undelivered = db.execute(f"SELECT worker,count(*) FROM messages WHERE {board.HELD} GROUP BY worker").fetchall()
    return rows, hidden, count, dict(undelivered)


def written(path):
    """When a board last changed. The workers' own times miss messages."""
    changed = path.stat().st_mtime_ns
    try:
        log = path.with_name(f"{path.name}-wal").stat()
    except FileNotFoundError:  # SQLite removes it at any time.
        return changed
    return max(changed, log.st_mtime_ns) if log.st_size else changed


def show(project, rows, hidden, count, undelivered, resolved):
    shorten([*rows, *hidden])
    groups = [{"key": key, "workers": [entry(row, undelivered, True) for row in rows if row["status"] in states]}
              for key, states in board.GROUPS]
    result = {"project": project, "groups": groups, "resolved": count, "stale_days": board.STALE_DAYS}
    if resolved:
        result["resolved_workers"] = [entry(row, undelivered, False) for row in hidden]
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
    current = branch(row["workspace"]) if is_open else None
    found = {**row, "branch": row["branch"] if current is None else current or None,
             "undelivered": undelivered.get(row["name"], 0)}
    del found["workspace"]
    return found


def branch(workspace):
    """The checked-out branch of a workspace, "" for none, or None if unknown. Git is not started for every worker."""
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
    return head.removeprefix("ref: refs/heads/") if head.startswith("ref: refs/heads/") else ""


def remote(path):
    """Whether Windows would look for this path on another machine, which a display must never wait for."""
    return PureWindowsPath(str(path)).drive.startswith("\\\\")
