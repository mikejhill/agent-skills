"""Local project board for Windows, Linux, and macOS. Only the coordinator assigns work."""
from contextlib import closing
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile

from . import sessions, skill, worktrees

HARNESSES = ("claude", "codex", "copilot")
# What record accepts. Resolved is set and cleared only by resolve and reopen.
STATUSES = ("Active", "Blocked", "Review", "Landing", "Idle", "Stopped", "Lost")
RUNNING = ("Reserved", "Active")
MODEL = r"[\w.:/\[\]-]{1,80}"
SETTINGS = {"max_workers": r"[1-9][0-9]?", **{f"worker_model_{name}": MODEL for name in HARNESSES},
            **{f"worker_effort_{name}": r"[a-z]{1,12}" for name in HARNESSES}, "worktree_root": r".{1,400}", "show_in_vscode": "on|off",
            "trust_workspaces": "on|off"}
# Used when neither the project nor the user chose. The alias follows new Opus releases as the CLI updates.
BUILTIN = {"worker_model_claude": "opus"}
GROUPS = (("waiting_on_you", ("Blocked", "Lost")), ("ready_for_review", ("Review",)),
          ("landing", ("Landing",)), ("working", ("Reserved", "Active")), ("idle", ("Idle", "Stopped")))
STALE_DAYS = 7
HELD = "kind='steer' AND status IN ('Undelivered','Unverified')"
MEMORY = "# Project Memory\n\nOne line per subject file in memory/. Keep this index short.\n\n## Goal\n\n## Index\n"
INSTRUCTIONS = ("# Project Instructions\n\nStanding rules every worker receives verbatim. Keep under 16,000 "
                "characters.\n")


def env_root(var, default):
    value = os.environ.get(var, "")
    return Path(value) if value and Path(value).is_absolute() else default


def home():
    """Durable per-user state: memory and instructions cannot be rebuilt, so never the cache."""
    if os.name == "nt":
        base = env_root("LOCALAPPDATA", Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = env_root("XDG_STATE_HOME", Path.home() / ".local" / "state")
    return base / "agent-skills" / "project-coordinator"


def legacy_home():
    if os.name == "nt":
        return env_root("LOCALAPPDATA", Path.home() / "AppData" / "Local") / "agent-skills" / "project-coordinator"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "agent-skills" / "project-coordinator"
    return env_root("XDG_CACHE_HOME", Path.home() / ".cache") / "agent-skills" / "project-coordinator"


def worktree_home():
    return env_root("XDG_DATA_HOME", Path.home() / ".local" / "share") / "agent-worktrees"


def legacy(name=None):
    """Boards the cache layout kept per slug and root, before projects were keyed by slug alone. No name: any slug."""
    base = legacy_home()
    if not base.is_dir():
        return []
    pattern = re.compile((re.escape(name) if name else r"[a-z0-9][a-z0-9-]{0,47}") + r"-[0-9a-f]{20}")
    # On Windows current and legacy boards share a parent; project() refuses slugs ending in this hash.
    return sorted(str(p) for p in base.iterdir()
                  if pattern.fullmatch(p.name) and p.is_dir() and not p.is_symlink())


def project(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", name) or re.search(r"-[0-9a-f]{20}$", name):
        raise ValueError("Use a lowercase project slug of at most 48 characters, not ending in a 20-digit hash.")
    return home() / name


def adopt(directory, source, session, harness, previous):
    """Move this slug's legacy board into place, after the same ownership checks as init."""
    if directory.exists():
        if not previous and not owned(directory, session, harness):
            displaced(directory, session)
        return
    found = legacy(directory.name)
    if source:
        # A session whose slug another coordinator took first brings its own board under a new slug.
        if str(Path(source)) not in found and not (
                str(Path(source)) in legacy() and owned(Path(source), session, harness)):
            raise ValueError("That legacy board is not one of this slug's. Check status for candidates.")
        found = [str(Path(source))]
    if len(found) > 1:
        # Older versions kept one board per slug and folder. This session's own board needs no question.
        claims = {path: owned(Path(path), session, harness) for path in found}
        mine = [path for path, claim in claims.items() if claim]
        found = mine if len(mine) == 1 and None not in claims.values() else found
    if len(found) > 1:
        raise ValueError("Several legacy boards share this slug. Pass --legacy with one of: " + "; ".join(found))
    if not found:
        return
    old = Path(found[0])
    if (old / "board.sqlite3").is_file():
        db = connect(old)
        try:
            row = db.execute("SELECT * FROM owner").fetchone()
            if db.execute("SELECT 1 FROM workers WHERE run IS NOT NULL").fetchone():
                raise ValueError(f"The legacy board {old} has a managed turn running. Wait for its run "
                                 "command to finish, or end it with --legacy-board <path> stop <worker>, then run "
                                 "init again. If that command has already exited, "
                                 "reconcile the worker with --legacy-board first.")
            if row and (row["session"], row["harness"]) != (session, harness) and previous != row["session"]:
                raise ValueError(f"The legacy board {old} has another owner. Check it with --legacy-board, then "
                                 "pass --replace.")
        finally:
            db.close()
    move(old, directory)


def coordinator(slug):
    """The Claude Code session that owns a project, or None when it cannot be told. Never changes the board."""
    path = project(slug) / "board.sqlite3"
    try:
        if path.parent.is_symlink() or path.is_symlink() or not private(path.parent):
            return None
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as db:
            row = db.execute("SELECT session, harness FROM owner").fetchone()
    except (sqlite3.Error, OSError):
        return None
    if row and row[1] != "claude":  # The worker's own record of its coordinator is out of date then.
        raise LookupError("The project's coordinator is not a Claude Code session.")
    # A coordinator that could not tell its session ID made one up.
    return row[0] if row and sessions.SESSION_ID.fullmatch(row[0]) else None


def displaced(directory, session):
    """Point a session at its own old board when another coordinator already upgraded under the same slug."""
    mine = [path for path in legacy(directory.name) if owned(Path(path), session)]
    if mine:
        raise ValueError(f"Another coordinator now uses the slug {directory.name}. This session's own board is still at "
                         f"{mine[0]}. Pick an unused slug, run init with --project <new slug> and --legacy <that path>, "
                         "and use the new slug from then on. Tell the user the new slug.")


def owned(directory, session, harness=None):
    """Whether this session owns a board, or None when the board cannot be read."""
    path = directory / "board.sqlite3"
    if path.is_symlink():
        return None
    if not path.is_file():
        return False
    try:
        with closing(sqlite3.connect(path, timeout=5)) as db:
            return db.execute("SELECT 1 FROM owner WHERE session=? AND harness=coalesce(?,harness)",
                              (session, harness)).fetchone() is not None
    except sqlite3.Error:
        return None


def move(old, new):
    new.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        old.rename(new)
        return
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
    staging = Path(tempfile.mkdtemp(prefix=f".{new.name}.migrating-", dir=new.parent))
    try:
        copy = staging / new.name
        shutil.copytree(old, copy, symlinks=True)
        copied = sorted(p.relative_to(copy) for p in copy.rglob("*"))
        if copied != sorted(p.relative_to(old) for p in old.rglob("*")):
            raise ValueError("Legacy board copy is incomplete. The original is unchanged.")
        if new.exists():
            raise ValueError("Another init already migrated this board. Run init again.")
        copy.rename(new)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    shutil.rmtree(old)


def private(directory):
    """Whether only this user can reach a folder. Windows keeps the state folder private by its location."""
    if os.name == "nt":
        return True
    info = directory.stat()
    return info.st_uid == os.getuid() and not info.st_mode & 0o077


def connect(directory, create=False):
    if create:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / "board.sqlite3"
    if directory.is_symlink() or path.is_symlink():
        raise ValueError("Refusing linked project state.")
    if directory.exists() and not private(directory):
        raise ValueError("Project state must be private to its owner.")
    if create:
        for name, text in (("MEMORY.md", MEMORY), ("INSTRUCTIONS.md", INSTRUCTIONS)):
            seed(directory / name, text)
        for name in ("memory", "files"):
            sub = directory / name
            if sub.is_symlink():
                raise ValueError(f"Refusing a linked {name} directory.")
            sub.mkdir(mode=0o700, exist_ok=True)
    if not create and not path.is_file():
        if legacy(directory.name):
            # A coordinator from before boards moved still looks for its project here.
            raise ValueError(f"This project's board is still where an older version kept it. {skill.REFUSED}")
        raise ValueError("No project here. Check the slug or run init.")
    db = sqlite3.connect(path, timeout=5, isolation_level="IMMEDIATE")
    db.row_factory = sqlite3.Row
    upgrade(db)
    return db


def upgrade(db):
    """Bring a board from any earlier version to the current schema; safe to repeat."""
    db.executescript("""
        CREATE TABLE IF NOT EXISTS owner (id INTEGER PRIMARY KEY CHECK(id=1), session TEXT, harness TEXT);
        CREATE TABLE IF NOT EXISTS workers (
            name TEXT PRIMARY KEY, role TEXT NOT NULL, backend TEXT, workspace TEXT, address TEXT,
            status TEXT, checkpoint TEXT, revision INTEGER, run TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY, worker TEXT, run TEXT, kind TEXT, body TEXT, status TEXT);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS roots (path TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS skill (id INTEGER PRIMARY KEY CHECK(id=1), fingerprint TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS address_idx ON workers(backend,address) WHERE address IS NOT NULL;
    """)
    def absent():
        columns = {row["name"] for row in db.execute("PRAGMA table_info(workers)")}
        return [name for name in ("harness", "model", "effort", "pr", "feedback", "repository", "branch", "made", "trust")
                if name not in columns]

    if absent():
        db.execute("BEGIN IMMEDIATE")  # Another command can be adding them at the same moment.
        for column in absent():
            db.execute(f"ALTER TABLE workers ADD COLUMN {column} TEXT")
    if db.execute("SELECT 1 FROM workers WHERE status='Retired'").fetchone():
        db.execute("UPDATE workers SET status='Resolved' WHERE status='Retired'")  # Its name before reopen existed.
    db.commit()


def seed(path, text):
    if path.is_symlink():
        raise ValueError(f"Refusing a linked {path.name}.")
    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(text)
    except FileExistsError:
        if not path.is_file():
            raise ValueError(f"{path.name} is not a regular file.") from None


def claim(db, session, harness, previous, root):
    """Take or keep ownership. Returns whether this owner last ran init with other skill instructions."""
    row = db.execute("SELECT * FROM owner").fetchone()
    before = row["session"] if row and harness == "claude" and row["session"] != session else None
    if not previous and before and sessions.moved(before, session):
        # Asking what runs takes a while, so it stays outside the transaction, which checks the owner again.
        live = [entry["id"] for entry in sessions.running() if entry["id"]]
        if set(sessions.continuing(before, live)) - {session}:
            raise ValueError("This session continues the owner's conversation, but another session of it runs too. "
                             "Ask the user which one coordinates, and have the other one closed.")
    else:
        before = None
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM owner").fetchone()
        same = bool(row) and row["session"] in (session, before)
        if row and not (same and row["harness"] == harness):
            if previous != row["session"] or db.execute("SELECT 1 FROM workers WHERE run IS NOT NULL").fetchone():
                raise ValueError("Already owned. Check status and reconcile live workers before an explicit takeover.")
        current = skill.fingerprint()  # Read once: an update between two reads would go unnoticed.
        changed = same and skill.stale(db, current)
        if row:
            # Older boards kept one model and effort for every CLI, chosen for the coordinator's CLI at the time.
            for key in ("worker_model", "worker_effort"):
                db.execute("INSERT OR IGNORE INTO settings SELECT ?, value FROM settings WHERE key=?",
                           (f"{key}_{row['harness']}", key))
                db.execute("DELETE FROM settings WHERE key=?", (key,))
        db.execute("INSERT OR REPLACE INTO owner VALUES(1,?,?)", (session, harness))
        skill.acknowledge(db, current)
        db.execute("INSERT OR IGNORE INTO roots VALUES(?)", (str(root.resolve()),))
    return changed


def off_limits(db):
    """Folders that must not hold worker workspaces: the coordinator's roots and its own data."""
    return [*(row["path"] for row in db.execute("SELECT path FROM roots")), str(home())]


def saved(db):
    # A setting that an older version saved may no longer exist.
    return {row["key"]: row["value"] for row in db.execute("SELECT * FROM settings") if row["key"] in SETTINGS}


def settings(db):
    """Settings in effect: the project's own, then the user's for every project, then the built-in ones."""
    return {**BUILTIN, **user_settings(), **saved(db)}


def visible_settings(db):
    """What status and init report. An unreadable user file must not hide a healthy project."""
    try:
        return {"settings": settings(db)}
    except (OSError, ValueError, sqlite3.Error) as exc:
        return {"settings": saved(db), "settings_error": f"Cannot read {user_file()}, which holds the settings for all "
                f"projects: {exc}. New work waits until it is repaired, or removed with the user's approval."}


def user_file():
    return home() / "user.sqlite3"  # Never a project: slugs cannot contain a dot.


def user_settings(changes=None):
    """Read what the user set for every project, after saving any changes. The database serializes coordinators."""
    path = user_file()
    if path.is_symlink():
        raise ValueError("Refusing linked user settings.")
    if not changes and not path.is_file():
        return {}
    with closing(sqlite3.connect(path, timeout=5, isolation_level="IMMEDIATE")) as db:
        db.row_factory = sqlite3.Row
        with db:
            if changes:  # Reads must not wait for another project's write.
                db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
            store(db, changes or {})
        return saved(db)


def literal(path):
    if str(Path(path)).startswith("\\\\?\\"):  # Python takes this Windows spelling of a folder for another folder.
        raise ValueError("Give the path without the \\\\?\\ prefix.")


def valid(key, value):
    if not re.fullmatch(SETTINGS[key], value):
        raise ValueError(f"Invalid {key}.")
    if key == "worktree_root":
        literal(value)
        if not Path(value).is_absolute():
            raise ValueError("Use an absolute worktree root.")


def cli_setting(kind, value, harness):
    """Split [<cli>=]<value>. A bare value is for the coordinator's own CLI: models and efforts differ between CLIs."""
    name, found, choice = value.partition("=")
    if not found:
        return f"{kind}_{harness}", value
    if name not in HARNESSES:
        raise ValueError(f"Name the CLI as one of {', '.join(HARNESSES)}, as in claude=opus.")
    return f"{kind}_{name}", choice


def configure(db, changes, user=False):
    """Save settings for this project, or for every project of this user. An empty value clears one."""
    changes = {key: value for key, value in changes.items() if value is not None}
    for key, value in changes.items():
        if value:
            valid(key, value)
    if user:
        return {"all_projects": user_settings(changes), "in_effect_here": settings(db)}
    store(db, changes)
    return settings(db)


def store(db, changes):
    for key, value in changes.items():
        if value:
            db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, value))
        else:
            db.execute("DELETE FROM settings WHERE key=?", (key,))


def worker(db, name):
    row = db.execute("SELECT * FROM workers WHERE name=?", (name,)).fetchone()
    if not row:
        raise ValueError("Unknown worker. Register the assignment first.")
    return dict(row)


def slug(name):
    if not re.fullmatch("[a-z][a-z0-9-]{0,47}", name):
        raise ValueError("Use a unique lowercase worker slug.")


def vacant(db, name):
    """Refuse a name that is malformed or that any worker has, resolved ones included."""
    slug(name)
    if db.execute("SELECT 1 FROM workers WHERE name=?", (name,)).fetchone():
        raise ValueError(f"A worker named {name} exists. Read status {name}, or pick another slug.")


def reserve(db, args, harness, made=None):
    """Add a worker. made describes the workspace if start has just made it: a worktree or a folder without a repository."""
    slug(args.worker)
    literal(args.workspace)
    if not args.workspace.is_dir():
        raise ValueError("Worker directory does not exist.")
    if worktrees.inside(args.workspace.resolve(), home().resolve()):
        raise ValueError("That is the coordinator's own data folder. Workers save results there but never start in it.")
    capacity(db)
    preset = settings(db)
    model = args.model or preset.get(f"worker_model_{harness}")
    effort = args.effort or preset.get(f"worker_effort_{harness}")
    # "default" means the CLI's own choice, over any setting.
    model, effort = (None if value == "default" else value for value in (model, effort))
    db.execute("""INSERT INTO workers(name,role,backend,harness,model,effort,workspace,status,checkpoint,revision)
               VALUES(?,?,?,?,?,?,?,?,?,1)""",
               (args.worker, args.role, args.backend, harness, model,
                effort, str(args.workspace.resolve()), "Reserved", args.note))
    if made:
        db.execute("UPDATE workers SET made=?, repository=?, branch=? WHERE name=?",
                   ("worktree" if "repository" in made else "folder", made.get("repository"), made.get("branch"), args.worker))


def note_trust(db, w, state):
    """Keep where the question about the worker's folder stands: asked, declined, or None once nothing is open.

    Like any other change it needs the revision that was read, so a slow command cannot undo an answer.
    """
    if state == w["trust"]:
        return
    with db:
        if not db.execute("UPDATE workers SET trust=?, revision=revision+1 WHERE name=? AND revision=?",
                          (state, w["name"], w["revision"])).rowcount:
            raise ValueError("The worker changed. Read status again.")


def capacity(db, joining=None, started=False):
    """Refuse one more running worker. With started, reservations that have not launched do not count."""
    limit = settings(db).get("max_workers")
    live = db.execute("""SELECT count(*) FROM workers WHERE name IS NOT ?
                      AND (status='Active' OR status='Reserved' AND (run IS NOT NULL OR ?))""",
                      (joining, not started)).fetchone()[0]
    if limit and live >= int(limit):
        raise ValueError(f"The user capped concurrent workers at {limit}. Finish, idle, or stop one first.")


def update(db, w, status, note, address=None, run=None, pr=None, feedback=None):
    if w["status"] == "Resolved":
        raise ValueError(f"{w['name']} is resolved. Run reopen {w['name']} first.")
    if status in RUNNING and w["status"] not in RUNNING:
        capacity(db, w["name"])
    elif status in RUNNING and w["status"] == "Reserved" and not w["run"]:
        capacity(db, w["name"], started=True)  # The limit may have dropped since the reservation.
    if not (address or w["address"]) and status not in ("Reserved", "Lost"):
        raise ValueError("Supply a verified session address.")
    # An empty pr detaches a finished one, so new work can get its own.
    owned_pr = w["pr"] if pr is None else pr or None
    switched = w["pr"] and owned_pr != w["pr"]
    seen = set() if switched else set(json.loads(w["feedback"] or "[]"))
    seen |= {item.strip() for item in (feedback or "").split(",") if item.strip()}
    cursor = json.dumps(sorted(seen)) if seen else None
    if status in ("Review", "Landing") and not owned_pr:
        raise ValueError("Record the pull request URL with --pr.")
    result = db.execute("""UPDATE workers SET status=?, checkpoint=?, address=coalesce(?,address), run=?,
                         pr=?, feedback=?, updated=CURRENT_TIMESTAMP,
                         revision=revision+1 WHERE name=? AND revision=?""",
                        (status, note, address, run, owned_pr, cursor, w["name"], w["revision"]))
    if not result.rowcount:
        raise ValueError("Worker changed. Read status again.")


def shared(db, w):
    """Whether another open worker uses this worker's workspace or a folder inside it."""
    own = Path(w["workspace"]).resolve()
    return any(worktrees.inside(Path(row["workspace"]).resolve(), own) for row in db.execute(
        "SELECT workspace FROM workers WHERE name!=? AND status!='Resolved'", (w["name"],)))


def resolve(db, w, note, place=None, released=False):
    """Hide a finished worker. Its session, report, and messages stay, so reopen can bring it back.

    released tells that its process was looked up and has ended, whatever the recorded status says.
    """
    if w["status"] == "Resolved":
        raise ValueError(f"{w['name']} is already resolved.")
    if w["run"] or not released and (w["status"] == "Active" or w["status"] == "Reserved" and w["address"]):
        raise ValueError("The worker is still running. Stop it, verify release, and record Stopped before resolving it.")
    place = place or {}
    db.execute("""UPDATE workers SET status='Resolved', checkpoint=?, repository=coalesce(?,repository),
               branch=?, updated=CURRENT_TIMESTAMP, revision=revision+1 WHERE name=?""",
               (f"{note}\nLast report:\n{w['checkpoint']}", place.get("repository"),
                place["branch"] if "repository" in place else w["branch"], w["name"]))
    result = worker(db, w["name"])
    if place and not shared(db, w):
        result.update({key: place[key] for key in ("remove", "keep", "ignored") if key in place})
    waiting = held(db, w["name"])
    if waiting:
        result["undelivered"] = waiting
    return result


def reopenable(db, w):
    if w["status"] != "Resolved":
        raise ValueError(f"{w['name']} is not resolved. Read its status.")
    if not w["address"]:
        capacity(db, w["name"])  # It becomes a reservation again.


def reopen(db, w, note=None, restored=None):
    """Return a resolved worker to where its recorded session can resume, or to a reservation if it never started."""
    reopenable(db, w)
    pr, feedback = w["pr"], w["feedback"]
    note = f"{note or 'Reopened.'}\nResolved with:\n{w['checkpoint']}"
    if restored and restored["base"] and pr:
        note += f"\nEarlier pull request: {pr}"  # New work on a new branch gets its own.
        pr = feedback = None
    db.execute("""UPDATE workers SET status=?, checkpoint=?, pr=?, feedback=?, branch=coalesce(?,branch),
               repository=coalesce(?,repository), updated=CURRENT_TIMESTAMP, revision=revision+1 WHERE name=?""",
               ("Stopped" if w["address"] else "Reserved", note, pr, feedback, restored and restored["branch"],
                restored and restored["repository"], w["name"]))
    result = worker(db, w["name"])
    if not w["address"]:
        result["next"] = "It never started a session. Start it like a new worker."
    elif w["backend"] == "managed":
        result["next"] = f"Continue its session with run {w['name']} \"<follow-up>\" [--write]."
    else:
        result["next"] = ("Record it Active, then continue its session with the probe's resume operation. If the session "
                          "cannot be resumed, record it Lost and give its last report to a successor.")
    if restored:
        start = f"a new branch {restored['branch']} from {restored['base']}" if restored["base"] else restored["branch"]
        result["restored"] = restored
        result["tell_worker"] = (
            f"Your worktree was removed and is back at {restored['workspace']} on {start}. Files that were never "
            "committed are gone." if restored["recreated"] else f"Your worktree is now on {start}.")
        if restored["base"]:
            result["tell_worker"] += " Deliver this work in a new pull request."
    return result


def stopping(db, run):
    return db.execute("SELECT 1 FROM messages WHERE run=? AND kind='stop' AND status IN ('Queued','Sent')",
                      (run,)).fetchone()


def stop(db, w):
    if not w["run"]:
        raise ValueError("No managed turn is running. Use the native controls for a native worker.")
    if stopping(db, w["run"]):
        raise ValueError("Stop already pending. Check status before retrying.")
    result = db.execute("INSERT INTO messages(worker,run,kind,body,status) VALUES(?,?,'stop','','Queued')",
                        (w["name"], w["run"]))
    return {"id": result.lastrowid, "delivery": "Queued"}


def send(db, w, text=None, source=None):
    """Store a message for a managed worker in any state. A live turn or the next one delivers it."""
    if w["backend"] != "managed":
        raise ValueError("Native worker. Check its live state, then use the probe's message or resume operation.")
    if w["status"] == "Resolved":
        raise ValueError(f"{w['name']} is resolved. Run reopen {w['name']} first, or reserve a successor and send "
                         f"<successor> --from {w['name']} for anything undelivered.")
    live = w["run"] and (w["harness"] or "codex") == "codex" and not stopping(db, w["run"])
    result = {"delivery": "Queued" if live else "Undelivered"}
    if source:
        if source == w["name"] or worker(db, source)["run"]:
            raise ValueError("Take messages only from another worker whose turn has ended.")
        if live:  # A running turn takes the text as it is, so the repeat notice goes into the body.
            db.execute("UPDATE messages SET body=? || body WHERE worker=? AND kind='steer' AND status='Unverified'",
                       ("[Possibly a repeat: skip whatever was already done for it]\n", source))
        moved = db.execute(f"UPDATE messages SET worker=?, run=?, status=coalesce(?,status) WHERE worker=? AND {HELD}",
                           (w["name"], w["run"] if live else None, "Queued" if live else None, source)).rowcount
        if not moved and not text:
            raise ValueError(f"{source} has no undelivered messages.")
        result["moved"] = moved
    if text:
        result["id"] = db.execute("INSERT INTO messages(worker,run,kind,body,status) VALUES(?,?,'steer',?,?)",
                                  (w["name"], w["run"] if live else None, text, result["delivery"])).lastrowid
    if live:
        result["next"] = ("The running turn receives it. If the turn ends first, it is listed under undelivered or a "
                          "follow-up turn delivers it. If status still shows it Queued after a minute, check that the "
                          "run command is alive. If that command has exited, recover the abandoned run.")
    elif w["run"]:
        result["next"] = "A follow-up turn delivers it when this turn ends. After a stop or a full-access turn, use deliver."
    elif w["status"] == "Lost":
        result["next"] = (f"Not delivered yet. Inspect the session, record {w['name']} Stopped with the evidence, then "
                          f"deliver {w['name']}. If it cannot resume, reserve a successor and send <successor> "
                          f"--from {w['name']}.")
    else:
        result["next"] = f"Not delivered yet. Start the turn that delivers it: deliver {w['name']} [--write]."
    return result


def held(db, name=None):
    """Messages no worker has confirmed, oldest first, including those of resolved and lost workers."""
    return [dict(r) for r in db.execute(
        f"SELECT id,worker,status,body FROM messages WHERE {HELD} AND (? IS NULL OR worker=?) ORDER BY id",
        (name, name))]


def take(db, name, run):
    """Hand every held message to a new turn. Returns the text that opens its prompt."""
    parts = []
    for row in held(db, name):
        repeat = (", possibly a repeat: skip whatever you already did for it" if row["status"] == "Unverified" else "")
        parts.append(f"[Coordinator message {row['id']}{repeat}]\n{row['body'].strip()}")
        db.execute("UPDATE messages SET status='Sent', run=? WHERE id=?", (run, row["id"]))
    return "\n\n".join(parts)


def settle(db, run):
    """Release an ended turn's messages, so the next turn delivers whatever this one did not confirm."""
    db.execute("""UPDATE messages SET run=NULL, status=CASE status WHEN 'Queued' THEN 'Undelivered'
               ELSE 'Unverified' END WHERE run=? AND kind='steer' AND status IN ('Queued','Sent')""", (run,))
    db.execute("UPDATE messages SET status='Unconfirmed' WHERE run=? AND kind='stop' AND status IN ('Queued','Sent')",
               (run,))


def age_days(stamp, now=None):
    then = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return ((now or datetime.now(timezone.utc)) - then).days


def digest(db):
    rows = [dict(r) for r in db.execute(
        """SELECT name,status,pr,updated,substr(checkpoint,1,200) AS checkpoint FROM workers
        WHERE status!='Resolved' ORDER BY updated DESC,name""")]
    groups = {key: [] for key, _ in GROUPS}
    for row in rows:
        for key, states in GROUPS:
            if row["status"] in states:
                if key == "idle" and age_days(row["updated"]) >= STALE_DAYS:
                    row["stale"] = True
                groups[key].append(row)
    return groups


def snapshot(db, directory, name=None, summary=False, resolved=None):
    owner = db.execute("SELECT * FROM owner").fetchone()
    result = {"directory": str(directory), "owner": dict(owner) if owner else None,
              **visible_settings(db), "roots": [r["path"] for r in db.execute("SELECT path FROM roots")]}
    stranded = legacy(directory.name)
    if stranded:
        result["legacy_boards"] = stranded
    waiting = held(db, name)
    if waiting:
        result["undelivered"] = waiting if name else [{**row, "body": row["body"][:200]} for row in waiting]
    hidden = db.execute("SELECT count(*) FROM workers WHERE status='Resolved'").fetchone()[0]
    if hidden:
        result["resolved"] = hidden
    if summary:
        return {**result, "digest": digest(db)}
    if name:
        rows = [worker(db, name)]
        messages = [dict(r) for r in db.execute(
            "SELECT id,kind,status FROM messages WHERE worker=? ORDER BY id DESC LIMIT 10", (name,))]
    else:
        # resolved is None for open workers, or the text to look for in resolved ones.
        rows = [dict(r) for r in db.execute(
            """SELECT name,backend,harness,status,address,pr,revision,updated,substr(role,1,140) AS role,
            substr(checkpoint,1,240) AS checkpoint FROM workers WHERE (status='Resolved')=?
            AND instr(lower(name||' '||role||' '||checkpoint||' '||coalesce(pr,'')),lower(?))
            ORDER BY updated DESC,name LIMIT 100""", (resolved is not None, resolved or ""))]
        messages = []
    return {**result, "workers": rows, "recent_controls": messages, "limit": None if name else 100}
