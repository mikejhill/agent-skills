"""Say what each open worker needs next, for a display, without a turn of the coordinator.

It asks Claude Code which sessions run and GitHub how the pull requests are, and changes nothing. Whether a worker without
a pull request is finished or still relevant takes judgment, so it says that it cannot tell.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import sqlite3
import subprocess

from . import board, handoff, pulls, sessions, trust, view

REQUESTS = 8  # At the same time.
MOVE_SECONDS = 5
HOUR = 3600
# A turn of a managed worker ends after a day at the latest, and a new worker starts within minutes.
TURN_LIMIT = 24 * HOUR
START_LIMIT = HOUR
TRUST_SECONDS = 60  # The coordinator trusts a folder that it made only after it has reserved the worker.
NEEDS_YOU, READY, COORDINATOR, UNCLEAR, IN_PROGRESS = "needs_you", "ready", "coordinator", "unclear", "in_progress"
PULLS = {
    "merged": (READY, "Its pull request is merged."),
    "closed": (NEEDS_YOU, "Its pull request was closed without a merge. Resolve it if the work is not needed."),
    "awaiting_review": (NEEDS_YOU, "Its pull request needs a review."),
    "awaiting_rereview": (NEEDS_YOU, "Its pull request needs another look from the reviewer."),
    "ready": (NEEDS_YOU, "Its pull request can be merged."),
    "conflict": (COORDINATOR, "Its pull request has conflicts."),
    "ci_failing": (COORDINATOR, "Checks fail on its pull request."),
    "feedback": (COORDINATOR, "Its pull request has new comments."),
    "changes_requested": (COORDINATOR, "The reviewer asked for changes."),
    "behind": (COORDINATOR, "Its pull request is behind its base branch."),
    "merge_blocked": (COORDINATOR, "Something blocks the merge of its pull request."),
    "draft": (COORDINATOR, "Its pull request is still a draft."),
    "ci_pending": (IN_PROGRESS, "Checks run on its pull request."),
    "landing": (IN_PROGRESS, "Its pull request merges by itself."),
    "mergeability_unknown": (IN_PROGRESS, "GitHub still computes whether its pull request can merge."),
}


def check(project, session):
    """What each open worker of this project needs, with the record that this was told from. A new message does not
    change the revision."""
    workers, undelivered = read(project, session)
    live, problem = running(workers)
    live.update({w["name"]: "untrusted" if w["backend"] == "claude" else "undecided" for w in workers
                 if w["status"] == "Reserved" and w["workspace"] and not w["address"] and not w["run"]
                 # The other CLIs can start without trust, so only an open question holds such a worker up.
                 and (w["backend"] == "claude" or w["trust"] == "asked") and trust.missing(w)})
    asked = [w for w in workers if w["pr"]]
    with ThreadPoolExecutor(REQUESTS) as pool:
        states = dict(pool.map(lambda w: (w["name"], pull(w)), asked))
    now = datetime.now(timezone.utc)
    found = {}
    for w in workers:
        held = undelivered.get(w["name"], 0)
        need, reason = assess(w, live.get(w["name"]), states.get(w["name"]), held, now)
        found[w["name"]] = {"need": need, "reason": reason, "revision": w["revision"], "undelivered": held}
    return {"project": project, "workers": found, **({"problem": problem} if problem else {})}


def read(project, session):
    """The open workers, from a board that stays as it is."""
    folder = board.project(project)
    path = folder / "board.sqlite3"
    if folder.is_symlink() or path.is_symlink() or not path.is_file() or not board.private(folder):
        raise ValueError("The board of this project cannot be read.")
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        owner = db.execute("SELECT session FROM owner").fetchone()
        rows, _, _, undelivered = view.read(db, False, (*view.FIELDS, "feedback", "run", "trust"))
    if not owner or owner["session"] != session and not sessions.moved(owner["session"], session):
        raise ValueError("Another session coordinates this project now.")
    return rows, undelivered


def running(workers):
    """What the sessions of the Claude Code workers do: working, asking, stopped with a question,
    idle, ended, or unknown. Others cannot be asked."""
    own = [w for w in workers if (w["harness"] or w["backend"]) == "claude" and w["address"]]
    if not own:
        return {}, None
    try:
        entries = handoff.running()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        return {w["name"]: "unknown" for w in own}, f"Claude Code did not say which sessions run: {error}"
    found = {}
    with sessions.within(MOVE_SECONDS) as limit:
        for w in own:
            limit.incomplete = False  # For this worker alone. Once the time has run out, the next search sets it again.
            held = [e for e in entries if w["address"] in (e.get("sessionId"), e.get("id"))]
            if activity(held) != "asking":
                # Moved to the background, it has a new ID, and the session it was moved from can run as well.
                ids = sessions.continuing(w["address"], [e["sessionId"] for e in entries if e.get("sessionId")])
                held += [e for e in entries if e.get("sessionId") in ids and e not in held]
            found[w["name"]] = activity(held)
            if limit.incomplete and found[w["name"]] not in ("asking", "working"):  # It can be busy under another ID.
                found[w["name"]] = "unknown"
    return found, None


def activity(entries):
    if any(e.get("status") == "waiting" for e in entries):
        return "asking"
    # An idle process with the state working waits between steps, such as for checks to finish.
    if any(e.get("status") not in ("idle", None) or e.get("state") == "working" for e in entries):
        return "working"
    if any(e.get("state") == "blocked" for e in entries):
        return "question"
    return "idle" if entries else "ended"


def pull(w):
    if not pulls.URL.fullmatch(w["pr"].rstrip("/")):  # Nobody looks at what a worker reported before this uses it.
        return {"state": "unknown", "action": "Its address has an unexpected form."}
    return pulls.look(w)


def assess(w, live, pr, undelivered, now):
    """The first thing that stands between this worker and its end, and who has to act on it."""
    age = (now - datetime.strptime(w["updated"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)).total_seconds()
    status, state = w["status"], pr["state"] if pr else None
    if live == "asking":
        return NEEDS_YOU, "Its session has a question open. Ask the coordinator about it and answer there."
    if live == "working" or w["run"] and age < TURN_LIMIT:
        return IN_PROGRESS, "It is working."
    if w["run"]:  # Until the coordinator has dealt with the turn, nothing can resolve the worker.
        return COORDINATOR, f"Its turn began over {since(age)} ago and never ended."
    if live == "untrusted" and age >= TRUST_SECONDS:
        return NEEDS_YOU, "It cannot start until you trust its folder. Tell the coordinator yes or no."
    if live == "undecided" and age >= TRUST_SECONDS:
        return NEEDS_YOU, "It waits for your yes or no on trusting its folder. After a no, it can still start."
    if (w["checkpoint"] or "").startswith("Reopened by the user"):  # The coordinator gives it no work of its own.
        return NEEDS_YOU, "You reopened it. Open it, or tell the coordinator what it should do."
    if status == "Reserved":
        return (IN_PROGRESS, "It is about to start.") if age < START_LIMIT else (
            COORDINATOR, f"It was set up {since(age)} ago and never started.")
    if status == "Blocked":
        return NEEDS_YOU, "It is blocked. Its checkpoint says by what. Answer in the coordinator."
    if undelivered:
        return COORDINATOR, "Messages to it were not delivered."
    if status == "Lost":
        return COORDINATOR, "Its session was lost."
    if live == "question" and PULLS.get(state, ("",))[0] != NEEDS_YOU:  # Otherwise that is probably the question.
        return COORDINATOR, "Its last turn ended with a question."
    is_unseen = live in (None, "unknown")
    if status == "Active" and is_unseen and age < TURN_LIMIT:
        return IN_PROGRESS, "It is working, as far as the board knows."
    if state == "merged":
        return PULLS[state] if live != "unknown" else (
            UNCLEAR, "Its pull request is merged, but it could not be told whether its session still works.")
    if status == "Active" and live != "question":
        return COORDINATOR, (f"The board has had it as working for {since(age)}." if is_unseen else
                             "It stopped working, but the board does not have its result.")
    if state in PULLS:
        return PULLS[state]
    if state:
        return UNCLEAR, f"Its pull request could not be read. {pr['action']}"
    return UNCLEAR, f"Idle for {since(age)}, without a pull request that tells whether it is finished."


def since(seconds):
    for size, unit in ((24 * HOUR, "day"), (HOUR, "hour"), (60, "minute")):
        if seconds >= size:
            count = int(seconds // size)
            return f"{count} {unit}{'s' if count > 1 else ''}"
    return "under a minute"
