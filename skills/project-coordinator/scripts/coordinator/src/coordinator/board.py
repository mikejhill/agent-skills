"""Local project board for Windows, Linux, and macOS. Only the coordinator assigns work."""
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import sys


def home():
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches"
    win = os.name == "nt"
    path = Path(os.environ.get("LOCALAPPDATA" if win else "XDG_CACHE_HOME", ""))
    return path if path.is_absolute() else Path.home() / ("AppData/Local" if win else ".cache")


def project(root, name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", name):
        raise ValueError("Use a lowercase project slug of at most 48 characters.")
    digest = hashlib.sha256(os.path.normcase(str(root.resolve(strict=True))).encode()).hexdigest()[:20]
    return home() / "agent-skills" / "project-coordinator" / f"{name}-{digest}"


def connect(directory, create=False):
    if create:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / "board.sqlite3"
    if directory.is_symlink() or path.is_symlink():
        raise ValueError("Refusing linked project state.")
    if os.name != "nt" and directory.exists():
        info = directory.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Project state must be private to its owner.")
    if create:
        memory = directory / "MEMORY.md"
        if memory.is_symlink():
            raise ValueError("Refusing a linked memory index.")
        try:
            with memory.open("x", encoding="utf-8") as index:
                index.write("# Project Memory\n\n## Goal\n\n## Decisions\n\n## Open Questions\n")
        except FileExistsError:
            if not memory.is_file():
                raise ValueError("Memory index is not a regular file.") from None
    if not create and not path.is_file():
        raise ValueError("No project here. Check the root and slug or run init.")
    db = sqlite3.connect(path, timeout=5, isolation_level="IMMEDIATE")
    db.row_factory = sqlite3.Row
    if create:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS owner (id INTEGER PRIMARY KEY CHECK(id=1), session TEXT, harness TEXT);
            CREATE TABLE IF NOT EXISTS workers (
                name TEXT PRIMARY KEY, role TEXT NOT NULL, backend TEXT, workspace TEXT, address TEXT,
                status TEXT, checkpoint TEXT, revision INTEGER, run TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY, worker TEXT, run TEXT, kind TEXT, body TEXT, status TEXT);
            CREATE UNIQUE INDEX IF NOT EXISTS address_idx ON workers(backend,address) WHERE address IS NOT NULL;
        """)
    return db


def claim(db, session, harness, previous):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM owner").fetchone()
        if row and (row["session"], row["harness"]) != (session, harness):
            if previous != row["session"] or db.execute("SELECT 1 FROM workers WHERE run IS NOT NULL").fetchone():
                raise ValueError("Already owned. Check status and reconcile live workers before an explicit takeover.")
        db.execute("INSERT OR REPLACE INTO owner VALUES(1,?,?)", (session, harness))


def worker(db, name):
    row = db.execute("SELECT * FROM workers WHERE name=?", (name,)).fetchone()
    if not row:
        raise ValueError("Unknown worker. Register the assignment first.")
    return dict(row)


def reserve(db, args):
    if not re.fullmatch("[a-z][a-z0-9-]{0,47}", args.worker):
        raise ValueError("Use a unique lowercase worker slug.")
    if not args.workspace.is_dir():
        raise ValueError("Worker directory does not exist.")
    db.execute("INSERT INTO workers(name,role,backend,workspace,status,checkpoint,revision) VALUES(?,?,?,?,?,?,1)",
               (args.worker, args.role, args.backend, str(args.workspace.resolve()), "Reserved", args.note))


def update(db, w, status, note, address=None, run=None):
    if w["status"] == "Retired":
        raise ValueError("Retired workers cannot receive work.")
    if not (address or w["address"]) and status not in ("Reserved", "Lost", "Retired"):
        raise ValueError("Supply a verified session address.")
    result = db.execute("""UPDATE workers SET status=?, checkpoint=?, address=coalesce(?,address), run=?,
                         updated=CURRENT_TIMESTAMP, revision=revision+1 WHERE name=? AND revision=?""",
                        (status, note, address, run, w["name"], w["revision"]))
    if not result.rowcount:
        raise ValueError("Worker changed. Read status again.")


def control(db, w, kind, text):
    if not w["run"]:
        raise ValueError("No managed turn. Use the native controls or resume the idle worker.")
    if db.execute("SELECT 1 FROM messages WHERE run=? AND kind='stop' AND status='Queued'", (w["run"],)).fetchone():
        raise ValueError("Stop already pending. Check status before retrying.")
    result = db.execute("INSERT INTO messages(worker,run,kind,body,status) VALUES(?,?,?,?, 'Queued')",
                        (w["name"], w["run"], kind, text))
    return {"id": result.lastrowid, "delivery": "Queued"}


def snapshot(db, directory, name=None):
    owner = db.execute("SELECT * FROM owner").fetchone()
    if name:
        rows = [worker(db, name)]
        messages = [dict(r) for r in db.execute(
            "SELECT id,kind,status FROM messages WHERE worker=? ORDER BY id DESC LIMIT 10", (name,))]
    else:
        rows = [dict(r) for r in db.execute(
            """SELECT name,backend,status,address,revision,substr(role,1,140) AS role,
            substr(checkpoint,1,240) AS checkpoint FROM workers WHERE status!='Retired'
            ORDER BY updated DESC,name LIMIT 100""")]
        messages = []
    return {"directory": str(directory), "owner": dict(owner) if owner else None,
            "workers": rows, "recent_controls": messages, "limit": None if name else 100}
