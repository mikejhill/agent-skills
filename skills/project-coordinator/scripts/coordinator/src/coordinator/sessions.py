"""Claude Code sessions: the earlier IDs of one that was moved to the background, and where to reach it now."""
import json
import os
from pathlib import Path
import re

from . import adapters

SESSION_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
MOVE_LIMIT = 20
FILE_LIMIT = 4 * 1024 * 1024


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
    return known[1:]


def moved_from(session):
    """The ID that the move to this one recorded, or ""."""
    try:
        jobs = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "jobs"
        with (jobs / session[:8] / "state.json").open("rb") as file:
            previous = json.loads(file.read(FILE_LIMIT))["movedFromSessionId"]
        return previous if SESSION_ID.fullmatch(previous) else ""
    except (OSError, ValueError, LookupError, TypeError, RuntimeError):  # RuntimeError: no home, or nested too deep.
        return ""


def running():
    """Every session that runs now, as {id, name}. Closed background sessions are left out."""
    listed = json.loads(adapters.probe(adapters.binary("claude"), "agents", "--json"))
    return [{"id": entry.get("sessionId"), "name": entry.get("name")} for entry in listed]


def locate(session):
    """The name that reaches a session now, also after a move. Never a guess: a wrong name reaches another session."""
    entries = running()
    earlier = {entry["id"]: ancestors(entry["id"]) for entry in entries if entry["id"]}
    found = [entry for entry in entries if entry["id"] == session or session in earlier.get(entry["id"], ())]
    # The conversation is in the newest one, even if an earlier session is still listed for a while.
    found = [entry for entry in found if not any(entry["id"] in earlier[other["id"]] for other in found)]
    if len(found) != 1:
        reason = "The session is not running." if not found else "Several sessions continue from this one."
    elif not found[0]["name"]:
        reason = "The session has no name."
    elif sum(entry["name"] == found[0]["name"] for entry in entries) > 1:
        reason = "Another session has the same name."
    else:
        return {"to": found[0]["name"], "session": found[0]["id"]}
    return {"to": None, "reason": f"{reason} Do not send. Put the report in your final message."}
