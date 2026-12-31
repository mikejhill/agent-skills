"""One local process per managed turn: a Codex stdio server, or a headless Claude Code or Copilot run."""
import json
import os
import re
from queue import Empty, Queue
import signal
import sqlite3
import subprocess
import tempfile
import threading
import time
import uuid

from . import board, briefs, sessions
from .adapters import binary


def receive(pipe, events):
    try:
        for line in pipe:
            events.put(json.loads(line))
    finally:
        events.put(None)


def run(db, w, prompt, access, seconds, roots=(), brief=None):
    """Run one turn, then follow-up turns for messages that arrived too late for it.

    access is read, write, or full; roots are extra paths the worker may use; brief wraps a first prompt.
    """
    if w["status"] == "Resolved":
        raise ValueError(f"{w['name']} is resolved. Run reopen {w['name']} first.")
    if w["backend"] != "managed" or w["run"] or w["status"] not in ("Reserved", "Blocked", "Review", "Landing", "Idle", "Stopped"):
        raise ValueError("Use a reserved or inactive managed worker.")
    if w["status"] != "Reserved" and not w["address"]:
        raise ValueError("Verify the original thread before retrying.")
    if opened(w):
        raise ValueError(f"The user has {w['name']} open, and a turn now would split its conversation. "
                         "Nothing was sent. Ask them to exit it, then run this again.")
    token, reports = uuid.uuid4().hex, []
    with db:
        board.update(db, w, "Reserved", w["checkpoint"], run=token)
        prompt = "\n\n".join(part for part in (board.take(db, w["name"], token), prompt) if part)
        if not prompt:
            raise ValueError("Nothing to deliver. Pass the instruction for this turn.")
        if brief and not w["address"]:
            prompt = brief(prompt)
    while token:
        # Full access is granted for one turn, so the next one needs its own command.
        token, prompt = turn(db, w, token, prompt, access, seconds, roots, reports, follow=access != "full")
        w = board.worker(db, w["name"])
    if len(reports) > 1:
        w["earlier_reports"] = reports[:-1]
    waiting = board.held(db, w["name"])
    if waiting:
        w["undelivered"] = waiting
    return w


def opened(w):
    """Whether a Claude Code session is open elsewhere. Claude Code itself lets two processes write to one conversation."""
    if w["harness"] != "claude" or not w["address"]:
        return False
    try:
        return any(entry["id"] == w["address"] for entry in sessions.running())
    except (OSError, ValueError, AttributeError, TypeError, subprocess.SubprocessError):  # Unknown is no reason to hold up the work.
        return False


def turn(db, w, token, prompt, access, seconds, roots, reports, follow):
    """Run one claimed turn and add its report to reports. Returns the follow-up's token and prompt, if any."""
    result, report, pr = "Lost", "Managed turn failed. Check the thread before retrying.", None
    try:
        if board.stopping(db, token):  # It arrived after this turn was claimed and before it started.
            result, report = "Stopped", f"Stopped before this turn started. Last report:\n{w['checkpoint']}"
        elif (w["harness"] or "codex") != "codex":
            result, report, pr = headless(db, token, w, prompt, access, seconds, roots)
        else:
            result, report = app_server(db, token, w, prompt, access, seconds, roots)
            if result in ("Idle", "Blocked"):
                result, pr, report = briefs.outcome(report)
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError, KeyError) as exc:
        report = f"Managed turn failed: {exc} Check the session before retrying."
        raise
    finally:
        # Also runs on an interrupt, so completed reports survive any failure.
        ahead = finish(db, w, token, result, report, pr, reports, follow)
    return ahead


def app_server(db, token, w, prompt, access, seconds, roots):
    # No context manager: its exit closes stdout, which blocks while a descendant holds the pipe open.
    proc = subprocess.Popen([binary("codex"), "app-server", "--listen", "stdio://"],
                            cwd=w["workspace"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace", **isolated())
    contain(proc)
    try:
        return exchange(db, token, proc, prompt, access, seconds, roots)
    finally:
        stop_tree(proc, grace=5)


def isolated():
    """Start each worker in its own process group so a stop reaches everything it launched."""
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def contain(proc):
    """On Windows, hold the worker's tree in a job: taskkill cannot find children of an exited parent."""
    if os.name == "nt":
        from .winjob import Job
        try:
            proc.job = Job(proc._handle)
        except OSError:
            stop_tree(proc)
            raise


def stop_tree(proc, grace=10):
    """End the worker and every descendant; never wait unbounded on pipes a child still holds."""
    if os.name == "nt":
        job = getattr(proc, "job", None)
        if job:
            proc.job = None
            job.end(grace)
        else:
            proc.kill()
    else:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except (ProcessLookupError, PermissionError):  # macOS reports a group of zombies as EPERM.
                break
            try:
                proc.wait(timeout=grace)
                os.killpg(proc.pid, 0)
            except (ProcessLookupError, PermissionError):
                break
            except subprocess.TimeoutExpired:
                continue
    if proc.stdin:
        try:
            proc.stdin.close()
        except OSError:
            pass
    try:
        proc.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        proc.kill()


def finish(db, w, token, result, report, pr, reports, follow):
    """Record a turn's end. In the same transaction, claim the follow-up turn if messages wait.

    The worker is never released in between, so no other command can start it, stop it, or take over the project.
    """
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = board.worker(db, w["name"])
        if current["run"] != token:
            return None, None
        if len(report) > 4000:
            report = report[:3960] + " [Truncated. Check the session.]"
        if pr and current["pr"] and pr != current["pr"]:
            report += f"\n[Coordinator: report named {pr}; ownership stays {current['pr']}. Use record --pr to switch.]"
            pr = None
            result = "Idle" if result == "Review" else result
        note = report
        if result == "Lost" and reports:
            note = "\n\n".join([report, "[Coordinator: reports completed earlier in this run]", *reports])
        elif result == "Lost":  # A successor needs the last report when the session cannot resume.
            note = f"{report}\n\n[Coordinator: checkpoint before this run]\n{current['checkpoint'][:8000]}"
        reports.append(report)
        board.update(db, current, result, note, pr=pr)
        # A stop can miss the end of its turn. It still means no further turn.
        stopped = db.execute("SELECT 1 FROM messages WHERE run=? AND kind='stop'", (token,)).fetchone()
        board.settle(db, token)
        if not follow or stopped or result in ("Lost", "Stopped") or not board.held(db, w["name"]):
            return None, None
        try:
            board.capacity(db, w["name"])
        except ValueError:  # The user lowered the limit during the turn. The messages wait for the next run.
            return None, None
        ahead = uuid.uuid4().hex
        board.update(db, board.worker(db, w["name"]), "Reserved", note, run=ahead)
        return ahead, board.take(db, w["name"], ahead)


def command(w, prompt, access, session, roots=()):
    """Build one headless turn. Returns argv and the prompt, which both CLIs read from stdin."""
    harness, resume = w["harness"], bool(w["address"])
    if harness == "claude":
        mode = {"read": "plan", "write": "auto", "full": "bypassPermissions"}[access]
        argv = [binary("claude"), "-p", "--output-format", "json", "--permission-mode", mode,
                "--resume" if resume else "--session-id", session]
        for root in roots:
            argv += ["--add-dir", str(root)]
        argv += ["--model", w["model"]] if w["model"] else []
        argv += ["--effort", w["effort"]] if w["effort"] else []
        return argv, prompt
    # Piped input is the prompt when -p is absent; no command-line length or quoting limits apply.
    argv = [binary("copilot"), "-s", "--no-ask-user", "--output-format", "text",
            "--resume" if resume else "--session-id", session]
    if access == "read":
        # Deny rules beat saved and session approvals; built-in MCP servers can act on GitHub.
        argv += ["--deny-tool", "write", "--deny-tool", "shell", "--deny-tool", "memory", "--disable-builtin-mcps"]
    else:
        argv += ["--allow-all-tools"]
    argv += ["--allow-all-paths"] if access == "full" else []
    for root in roots:
        argv += ["--add-dir", str(root)]
    argv += ["--model", w["model"]] if w["model"] else []
    argv += ["--reasoning-effort", w["effort"]] if w["effort"] else []
    return argv, prompt


def environment(db, w):
    """The environment of a turn, or None for this process's own.

    The VS Code extension hides a session by the client that its file names near the start, or near the end when the
    brief is long, so each turn has to name another one than claude -p. Claude Code keeps the name that is set here. That
    is undocumented, and Anthropic gets the name too, so the user has to turn it on.
    """
    if w["harness"] != "claude" or board.settings(db).get("show_in_vscode") != "on":
        return None
    return {**os.environ, "CLAUDE_CODE_ENTRYPOINT": "project-coordinator"}


def delivered(db, token):
    """Confirm the messages that opened this turn's prompt."""
    with db:
        db.execute("UPDATE messages SET status='Accepted' WHERE run=? AND kind='steer' AND status='Sent'", (token,))


def headless(db, token, w, prompt, access, seconds, roots):
    session = w["address"] or str(uuid.uuid4())
    argv, stdin = command(w, prompt, access, session, roots)
    env = environment(db, w)
    with db:
        board.update(db, board.worker(db, w["name"]), "Active", w["checkpoint"], address=session, run=token)
    deadline = time.monotonic() + seconds
    # Files, not pipes: a descendant that keeps an output handle open cannot hang the coordinator.
    with tempfile.TemporaryFile() as feed, tempfile.TemporaryFile() as sink, tempfile.TemporaryFile() as errors:
        feed.write(stdin.encode("utf-8"))
        feed.seek(0)
        proc = subprocess.Popen(argv, cwd=w["workspace"], env=env, stdin=feed,
                                stdout=sink, stderr=errors, **isolated())
        contain(proc)
        try:
            while True:
                try:
                    proc.wait(timeout=0.25)
                    break
                except subprocess.TimeoutExpired:
                    pass
                stop = db.execute("SELECT id FROM messages WHERE run=? AND kind='stop' AND status='Queued'",
                                  (token,)).fetchone()
                if stop:
                    with db:
                        db.execute("UPDATE messages SET status='Accepted' WHERE id=?", (stop["id"],))
                    return "Stopped", "Stopped by the coordinator. Inspect partial work before resuming.", None
                if time.monotonic() > deadline:
                    raise ValueError("Worker timed out. Verify partial work before retrying.")
        finally:
            # However the turn ends, nothing it started may keep running after the lock is released.
            stop_tree(proc)
        sink.seek(0)
        errors.seek(0)
        out = sink.read().decode("utf-8", "replace")
        err = errors.read().decode("utf-8", "replace")
    if proc.returncode:
        detail = err.strip() or out.strip()
        try:
            detail = str(json.loads(out).get("result") or detail)
        except (ValueError, AttributeError):
            pass
        raise ValueError(f"Headless turn exited {proc.returncode}: {detail[-300:]}")
    report = out.strip()
    if w["harness"] == "claude":
        data = json.loads(out)
        if data.get("session_id") not in (None, session):
            raise ValueError("Resume returned a different session.")
        if data.get("is_error"):
            raise ValueError(f"Turn failed: {str(data.get('result'))[:300]}")
        report = str(data.get("result") or "").strip()
    if not report:
        raise ValueError("Turn ended with no report. Check the session.")
    result, pr, report = briefs.outcome(report)
    delivered(db, token)
    return result, report, pr


def turn_params(w, thread, prompt, access, roots):
    if access == "read":
        policy = {"type": "readOnly"}
    elif access == "write":
        policy = {"type": "workspaceWrite", "networkAccess": True, "writableRoots": [str(r) for r in roots]}
    else:
        policy = {"type": "dangerFullAccess"}
    params = {"threadId": thread, "input": [{"type": "text", "text": prompt}], "sandboxPolicy": policy}
    if w["model"]:
        params["model"] = w["model"]
    if w["effort"]:
        params["effort"] = w["effort"]
    return params


def exchange(db, token, proc, prompt, access, seconds, roots=()):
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

    send("initialize", {"clientInfo": {"name": "project_coordinator", "version": "2.0.0"}}, 1)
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
                with db:
                    db.execute("UPDATE messages SET status='Sent' WHERE id=?", (row["id"],))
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
            raise ValueError(f"The worker asked for {asked(method, params)}, which nobody can answer there, so its turn ended and "
                             "the step did not run. Check partial work and record it Stopped. Then run it again and tell it "
                             "to prepare that step without running it. Ask the user about the step in this conversation.")
        if key in pending:
            row = pending.pop(key)
            with db:
                if "error" in event and row["kind"] == "steer":  # Usually the turn ended first: keep the message.
                    db.execute("UPDATE messages SET status='Undelivered', run=NULL WHERE id=?", (row["id"],))
                else:
                    db.execute("UPDATE messages SET status=? WHERE id=?",
                               ("Rejected" if "error" in event else "Accepted", row["id"]))
        elif "error" in event:
            raise ValueError(f"App Server rejected request {key}. Check authentication, sandbox and thread ID.")
        elif key == 1:
            send("initialized", {})
            # The turn sets its own access. A thread opened with write access makes Codex save trust for the main checkout,
            # which is the user's to decide. trust.py settles that.
            settings = {"cwd": w["workspace"], "approvalPolicy": "on-request", "sandbox": "read-only"}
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
            send("turn/start", turn_params(w, thread, prompt, access, roots), 3)
        elif key == 3:
            turn = event["result"]["turn"]["id"]
            delivered(db, token)
        elif thread and params.get("threadId") == thread:
            item = params.get("item", {})
            if method == "item/completed" and item.get("type") == "agentMessage" and params.get("turnId") == turn:
                latest = item["text"]
                brief = latest if len(latest) <= 4000 else latest[:3960] + " [Truncated. Check thread.]"
                with db:
                    db.execute("UPDATE workers SET checkpoint=? WHERE run=?", (brief, token))
            if method == "turn/completed" and params["turn"]["id"] == turn:
                status = params["turn"]["status"]
                if status == "completed" and latest:
                    return ("Blocked" if latest.startswith("BLOCKED") else "Idle"), latest
                if status == "interrupted":
                    return "Stopped", latest or "Interrupted"
                raise ValueError(f"Turn ended with status {status} and no usable result. Check the session.")
    raise ValueError("Worker timed out. Verify partial work before retrying.")


def asked(method, params):
    """What a request of the App Server is about. Only the program is named, because the board keeps this text and the
    arguments can hold a password or token."""
    command = params.get("command")
    words = list(map(str, command)) if isinstance(command, list) else str(command or "").split()
    program = re.split(r"[\\/]", words[0])[-1] if words else ""
    return f"{method}: {program}" if re.fullmatch(r"[\w.-]{1,40}", program) else method
