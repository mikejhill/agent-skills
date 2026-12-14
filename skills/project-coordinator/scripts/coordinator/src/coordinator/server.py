"""One local Codex stdio server per managed turn. Windows, Linux, and macOS."""
import json
import os
from queue import Empty, Queue
import subprocess
import threading
import time
import uuid

from . import board
from .adapters import binary


def receive(pipe, events):
    try:
        for line in pipe:
            events.put(json.loads(line))
    finally:
        events.put(None)


def run(db, w, prompt, write, seconds):
    if w["backend"] != "managed" or w["run"] or w["status"] not in ("Reserved", "Blocked", "Idle", "Stopped"):
        raise ValueError("Use a reserved or inactive managed worker.")
    if w["status"] != "Reserved" and not w["address"]:
        raise ValueError("Verify the original thread before retrying.")
    token = uuid.uuid4().hex
    with db:
        board.update(db, w, "Reserved", w["checkpoint"], run=token)
    result = "Lost"
    report = "Managed turn failed. Check the thread before retrying."
    try:
        with subprocess.Popen([binary("codex"), "app-server", "--listen", "stdio://"],
                              cwd=w["workspace"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                              creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0) as proc:
            try:
                result, report = exchange(db, token, proc, prompt, write, seconds)
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
    finally:
        with db:
            db.execute("BEGIN IMMEDIATE")
            current = board.worker(db, w["name"])
            if current["run"] == token:
                board.update(db, current, result, report)
                db.execute("UPDATE messages SET status='Unconfirmed' WHERE run=? AND status='Queued'", (token,))
    return board.worker(db, w["name"])


def exchange(db, token, proc, prompt, write, seconds):
    inbox = Queue()
    threading.Thread(target=receive, args=(proc.stdout, inbox), daemon=True).start()
    deadline = time.monotonic() + seconds
    pending = {}
    turn = None
    latest = ""
    w = dict(db.execute("SELECT * FROM workers WHERE run=?", (token,)).fetchone())
    thread = w["address"]

    def send(method, params, serial=None):
        packet = {"method": method, "params": params}
        if serial is not None:
            packet["id"] = serial
        proc.stdin.write(json.dumps(packet) + "\n")
        proc.stdin.flush()

    send("initialize", {"clientInfo": {"name": "project_coordinator", "version": "1.0.0"}}, 1)
    while time.monotonic() < deadline:
        if not turn or pending:
            stop = db.execute("SELECT id FROM messages WHERE run=? AND kind='stop' AND status='Queued'",
                              (token,)).fetchone()
            if stop:
                deadline = min(deadline, time.monotonic() + 15)
        if turn and not pending:
            row = db.execute("SELECT * FROM messages WHERE run=? AND status='Queued' ORDER BY kind='stop' DESC,id LIMIT 1",
                             (token,)).fetchone()
            if row:
                serial = row["id"] + 3
                pending[serial] = row
                if row["kind"] == "stop":
                    send("turn/interrupt", {"threadId": thread, "turnId": turn}, serial)
                    deadline = min(deadline, time.monotonic() + 15)
                else:
                    send("turn/steer", {"threadId": thread, "expectedTurnId": turn,
                                        "input": [{"type": "text", "text": row["body"]}]}, serial)
        try:
            event = inbox.get(timeout=0.25)
        except Empty:
            continue
        if event is None:
            raise ValueError("Local App Server disconnected. Inspect the thread before resuming.")
        key, method = event.get("id"), event.get("method")
        params = event.get("params") or {}
        if method and key is not None:
            raise ValueError(f"Worker requires interactive input ({method}). Resolve in the worker session.")
        if key in pending:
            row = pending.pop(key)
            with db:
                db.execute("UPDATE messages SET status=? WHERE id=?",
                           ("Rejected" if "error" in event else "Accepted", row["id"]))
        elif "error" in event:
            raise ValueError(f"App Server rejected request {key}. Check authentication, sandbox and thread ID.")
        elif key == 1:
            send("initialized", {})
            settings = {"cwd": w["workspace"], "approvalPolicy": "on-request",
                        "sandbox": "workspace-write" if write else "read-only"}
            if thread:
                settings["threadId"] = thread
            send("thread/resume" if thread else "thread/start", settings, 2)
        elif key == 2:
            actual = event["result"]["thread"]["id"]
            if thread and thread != actual:
                raise ValueError("Resume returned a different thread.")
            thread = actual
            with db:
                board.update(db, w, "Active", w["checkpoint"], address=thread, run=token)
            send("turn/start", {"threadId": thread, "input": [{"type": "text", "text": prompt}]}, 3)
        elif key == 3:
            turn = event["result"]["turn"]["id"]
        elif thread and params.get("threadId") == thread:
            item = params.get("item", {})
            if method == "item/completed" and item.get("type") == "agentMessage" and params.get("turnId") == turn:
                text = item["text"]
                latest = text if len(text) <= 4000 else text[:3960] + " [Truncated. Check thread.]"
                with db:
                    db.execute("UPDATE workers SET checkpoint=? WHERE run=?", (latest, token))
            if method == "turn/completed" and params["turn"]["id"] == turn:
                status = params["turn"]["status"]
                if status == "completed" and latest:
                    return ("Blocked" if latest.startswith("BLOCKED") else "Idle"), latest
                if status == "interrupted":
                    return "Stopped", latest or "Interrupted"
                raise ValueError(f"Turn ended with status {status} and no usable result. Check the session.")
    raise ValueError("Worker timed out. Verify partial work before retrying.")
