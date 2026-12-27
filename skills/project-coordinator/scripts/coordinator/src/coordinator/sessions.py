"""Claude Code sessions: the earlier IDs of one that was moved to the background, and where to reach it now."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import re
import subprocess
import time

from . import adapters

SESSION_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
MOVE_LIMIT = 20
FILE_LIMIT = 4 * 1024 * 1024
RECORD = b'"continued-in"'
RECORD_LIMIT = 4096
BLOCK = 4 * 1024 * 1024
TRANSCRIPT_LIMIT = 512 * 1024 * 1024
LIMIT = ContextVar("limit", default=None)
# Without a console of its own, this process would make Windows open one for every program it starts.
HIDDEN = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
STOP_LIMIT = 5


class Limit:
    """One time limit for several lookups.

    With incomplete, a move can be missing from what they found. With stopped, that is because the time ran out.
    """

    def __init__(self, seconds):
        self.deadline = time.monotonic() + seconds
        self.incomplete = self.stopped = False


@contextmanager
def within(seconds):
    """Apply one limit to every lookup inside this block. At its end they stop reading and return what they have."""
    limit = Limit(seconds)
    token = LIMIT.set(limit)
    try:
        yield limit
    finally:
        LIMIT.reset(token)


def expired():
    limit = LIMIT.get()
    if limit is None or time.monotonic() < limit.deadline:
        return False
    limit.incomplete = limit.stopped = True
    return True


def ancestors(session):
    """The IDs this session had before, newest first, or [] when there are none or they cannot be told.

    Moving a session to the background gives the conversation a new ID, and Claude Code records the old one in a file
    it does not document. So whatever is wrong with that file means no earlier ID, never an error. The transcript also
    says where a conversation came from, but it says the same of a fork, which is another session.
    """
    known = [session]
    while len(known) <= MOVE_LIMIT and SESSION_ID.fullmatch(known[-1]):  # Checked before it becomes part of a path.
        previous = moved_from(known[-1])
        if not previous or previous in known:
            break
        known.append(previous)
    if len(known) > MOVE_LIMIT and (limit := LIMIT.get()):
        limit.incomplete = True  # There can be earlier ones.
    return known[1:]


def moved_from(session):
    """The ID that the move to this one recorded, or ""."""
    if expired():
        return ""
    try:
        jobs = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "jobs"
        with (jobs / session[:8] / "state.json").open("rb") as file:
            record = json.loads(file.read(FILE_LIMIT))
        # The folder has only the first part of the ID, so the record has to say whose it is.
        previous = record["movedFromSessionId"] if record["sessionId"] == session else ""
        return previous if SESSION_ID.fullmatch(previous) else ""
    except (OSError, ValueError, LookupError, TypeError, RuntimeError):  # RuntimeError: no home, or nested too deep.
        return ""


def continued_in(session):
    """The IDs this session went on under, oldest first, or [] when there are none or they cannot be told.

    Claude Code drops the record that ancestors() reads at the first turn after the move. The transcript of the session
    that was moved keeps a line that names the next ID. A fork adds no such line. With several, the last one counts.
    The transcript's format is not documented either.
    """
    known = [session]
    while len(known) <= MOVE_LIMIT and SESSION_ID.fullmatch(known[-1]):  # Checked before it becomes part of a path.
        following = next_id(known[-1])
        if not following or following in known:
            break
        known.append(following)
    return known[1:]


def next_id(session):
    """The ID that the last move of this session gave the conversation, or ""."""
    return next(next_ids(session), "")


def next_ids(session):
    """The IDs that the moves of this session gave the conversation, last first. One that was resumed can move again."""
    try:
        projects = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
        if expired():
            return
        for transcript in projects.glob(f"*/{session}.jsonl"):
            for line in records(transcript):
                try:
                    record = json.loads(line)
                    if (record["type"], record["sessionId"]) == ("continued-in", session) and SESSION_ID.fullmatch(
                            record["continuedInSessionId"]):
                        yield record["continuedInSessionId"]
                except (ValueError, LookupError, TypeError, RecursionError):
                    continue  # The same words inside a message, or half a line.
    except (OSError, RuntimeError):  # RuntimeError: no home.
        return


def records(transcript):
    """The short lines that can be a move, last first. A session that was resumed after its move has it far from the end."""
    with transcript.open("rb") as file:
        size = start = file.seek(0, os.SEEK_END)
        rest = b""
        while start > 0 and size - start < TRANSCRIPT_LIMIT:
            if expired():
                return
            end, start = start, max(0, start - BLOCK)
            file.seek(start)
            data = file.read(end - start) + rest
            if RECORD in data:
                yield from (line for line in reversed(data.split(b"\n")) if RECORD in line and len(line) <= RECORD_LIMIT)
            rest = data.partition(b"\n")[0]  # Its beginning is in the block before.
            if len(rest) > RECORD_LIMIT:
                rest = b""
        if start > 0 and (limit := LIMIT.get()):
            limit.incomplete = True  # The move can be in the part that was not read.


def moved(old, new):
    """Whether one conversation went on from the old ID to the new one. A fork is another conversation."""
    return old != new and new in continuing(old, [new])


def continuing(session, others):
    """Which of these IDs belong to the conversation of this session or a later one. Each move may be in either record."""
    later, waiting = {session}, [session]
    while waiting and len(later) <= MOVE_LIMIT:
        current = waiting.pop()
        if SESSION_ID.fullmatch(current):  # Checked before it becomes part of a path.
            new = set(next_ids(current)) - later
            later |= new
            waiting += new
    if waiting and (limit := LIMIT.get()):
        limit.incomplete = True  # A session that was not looked at can have moved on.
    return [other for other in others if other in later or not later.isdisjoint(ancestors(other))]


def running():
    """Every session that runs now, as {id, name}. Closed background sessions are left out."""
    listed = json.loads(adapters.probe(adapters.binary("claude"), "agents", "--json"))
    return [{"id": entry.get("sessionId"), "name": entry.get("name")} for entry in listed]


def release(session):
    """End the background process of an idle session, so that another program can open the conversation.

    Claude Code stops a busy one without asking, and two processes on one conversation mix it up. The conversation, its
    name, model, and mode are kept, and it can go on in the background once the other program has closed it.
    """
    if not SESSION_ID.fullmatch(session):
        raise ValueError("Pass the full session ID.")
    held = background(session)
    for entry in held:
        # Working with an idle process means that it waits between steps, such as for checks to finish.
        if entry.get("status") != "idle" or entry.get("state") == "working":
            return {"released": False, "reason": "It is working or waits for an answer."}
    for entry in held:
        claude("stop", entry["id"])
    deadline = time.monotonic() + STOP_LIMIT
    while held and background(session):
        if time.monotonic() > deadline:
            return {"released": False, "reason": "Its background process did not end."}
        time.sleep(0.2)
    return {"released": True}


def background(session):
    """The background processes that hold this session. A closed one stays listed, without a process ID."""
    return [entry for entry in json.loads(claude("agents", "--json", "--all"))
            if entry.get("sessionId") == session and entry.get("kind") == "background" and entry.get("pid")]


def claude(*args):
    result = subprocess.run([adapters.binary("claude"), *args], stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=10, encoding="utf-8", errors="replace", **HIDDEN)
    if result.returncode:
        raise ValueError(f"claude {args[0]} failed: {oneline(result.stderr or result.stdout)}")
    return result.stdout


def oneline(text):
    return " ".join(text.split())[:200]


def locate(session):
    """The name that reaches a session now, also after a move. Never a guess: a wrong name reaches another session."""
    entries = running()
    current = continuing(session, [entry["id"] for entry in entries if entry["id"]])
    found = [entry for entry in entries if entry["id"] in current]
    if len(found) != 1:  # Someone can resume the earlier session after a move. Then nothing tells which one coordinates.
        reason = "The session is not running." if not found else "Several sessions continue from this one."
    elif not found[0]["name"]:
        reason = "The session has no name."
    elif sum(entry["name"] == found[0]["name"] for entry in entries) > 1:
        reason = "Another session has the same name."
    else:
        return {"to": found[0]["name"], "session": found[0]["id"]}
    return unreachable(reason)


def unreachable(reason):
    return {"to": None, "reason": f"{reason} Do not send. Put the report in your final message."}
