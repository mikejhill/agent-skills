"""Hand a Claude Code background session to the VS Code extension, which can only start a process of its own."""
import json
import os
import subprocess
import time

from . import adapters, board, sessions

# Without a console of its own, this process would make Windows open one for every program it starts.
HIDDEN = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
STOP_LIMIT = 5
OPENING_LIMIT = 60


def release(session):
    """End the background process of an idle session, so that another program can open the conversation.

    Claude Code stops a busy one without asking, and two processes on one conversation mix it up. The conversation, its
    name, model, and mode are kept, and it can go on in the background once the other program has closed it. "was" tells
    where it was: in the background, open in another program, or closed.
    """
    if not sessions.SESSION_ID.fullmatch(session):
        raise ValueError("Pass the full session ID.")
    is_kept = is_opening(session)  # An earlier click may still wait for its tab, so a failure now keeps its mark.
    try:
        mark(session)  # Before the look, so that the coordinator cannot wake it from here on.
    except OSError as error:
        return {"released": False, "reason": f"The coordinator could not be told to wait: {error}"}
    try:
        live = processes(session)
        held = [entry for entry in live if entry.get("kind") == "background"]
        for entry in held:
            # Working with an idle process means that it waits between steps, such as for checks to finish. Blocked with
            # an idle one means that its turn ended with a question. An open dialog has another status.
            if entry.get("status") != "idle" or entry.get("state") not in ("done", "blocked"):
                return {"released": False, "reason": "It is working or waits for an answer."}
        for entry in held:
            claude("stop", entry["id"])
        deadline = time.monotonic() + STOP_LIMIT
        while held and any(entry.get("kind") == "background" for entry in processes(session)):
            if time.monotonic() > deadline:
                return {"released": False, "reason": "Its background process did not end."}
            time.sleep(0.2)
        is_kept = True
        return {"released": True, "was": "open" if len(live) > len(held) else "background" if held else "closed"}
    finally:
        if not is_kept:
            unmark(marker(session))


def processes(session):
    """The processes that hold this session. A closed one stays listed, without a process ID."""
    return [entry for entry in json.loads(claude("agents", "--json", "--all"))
            if entry.get("sessionId") == session and entry.get("pid")]


def claude(*args):
    result = subprocess.run([adapters.binary("claude"), *args], stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=10, encoding="utf-8", errors="replace", **HIDDEN)
    if result.returncode:
        raise ValueError(f"claude {args[0]} failed: {' '.join((result.stderr or result.stdout).split())[:200]}")
    return result.stdout


def marker(session):
    """One file for each session, so that two clicks at once cannot undo each other. Its time is that of the click."""
    return board.home() / f"opening.{session}"  # Never a project: slugs cannot contain a dot.


def is_opening(session):
    return is_recent(marker(session))


def is_recent(path):
    try:
        return abs(time.time() - path.stat().st_mtime) < OPENING_LIMIT
    except OSError:
        return False


def mark(session):
    board.home().mkdir(parents=True, exist_ok=True)
    marker(session).touch()
    for path in board.home().glob("opening.*"):
        if not is_recent(path):
            unmark(path)


def unmark(path):
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass  # It ends by itself after OPENING_LIMIT.


def check(session):
    """Refuse to wake a session that the user is opening. Two processes would split its conversation.

    The background process does not count as the new one: it may be about to end.
    """
    if is_opening(session) and not any(entry.get("kind") == "interactive" for entry in processes(session)):
        raise ValueError("The user is opening this worker in VS Code. Send nothing yet. Look it up again in a minute: "
                         "message it if it is running then, or resume it otherwise.")
