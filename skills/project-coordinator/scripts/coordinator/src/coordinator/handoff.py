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
    mark(session, True)  # Before the look, so that the coordinator cannot wake it from here on.
    released = False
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
        released = True
        return {"released": True, "was": "background" if held else "open" if live else "closed"}
    finally:
        if not released:
            mark(session, False)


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


def file():
    return board.home() / "opening.json"  # Never a project: slugs cannot contain a dot.


def marks():
    """The sessions that the user is opening, with the time of the click. A lost or broken file only loses the warning."""
    try:
        found = json.loads(file().read_text(encoding="utf-8"))
        return {session: at for session, at in found.items() if 0 <= time.time() - at < OPENING_LIMIT}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def mark(session, is_opening):
    found = {key: at for key, at in marks().items() if key != session}
    if is_opening:
        found[session] = time.time()
    try:
        part = file().with_name(f"opening.{os.getpid()}.tmp")
        part.write_text(json.dumps(found), encoding="utf-8")
        part.replace(file())
    except OSError:
        pass


def check(session):
    """Refuse to wake a session that the user is opening. Two processes would split its conversation."""
    if session in marks() and not any(entry["id"] == session for entry in sessions.running()):
        raise ValueError("The user is opening this worker in VS Code. Send nothing yet. Look it up again in a minute: "
                         "message it if it is running then, or resume it otherwise.")
