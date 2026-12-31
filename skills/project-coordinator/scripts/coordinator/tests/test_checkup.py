"""One look at every open worker says what it needs next, and changes nothing."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
from coordinator import checkup, cli, handoff, pulls, sessions, trust
from test_view import create, state  # noqa: F401  (fixture)

IDS = [f"0123abc{digit}-1111-4222-8333-444444444444" for digit in range(8)]
PR = "https://github.com/o/r/pull/7"
IDLE = {"kind": "background", "status": "idle", "state": "done"}
BUSY = {"kind": "background", "status": "busy", "state": "working"}
BETWEEN_STEPS = {"kind": "background", "status": "idle", "state": "working"}
QUESTION = {"kind": "background", "status": "idle", "state": "blocked"}
DIALOG = {"kind": "background", "status": "waiting", "state": "blocked"}


def ago(**time):
    return (datetime.now(timezone.utc) - timedelta(**time)).strftime("%Y-%m-%d %H:%M:%S")


@pytest.fixture
def live(monkeypatch):
    """The sessions that Claude Code lists."""
    entries = []
    monkeypatch.setattr(handoff, "running", lambda: entries)
    monkeypatch.setattr(sessions, "continuing", lambda session, others: {session})
    monkeypatch.setattr(trust, "missing", lambda w: None)  # Never the developer's own record.
    return entries


@pytest.fixture
def github(monkeypatch):
    """What GitHub says about each pull request."""
    answers = {}
    monkeypatch.setattr(pulls, "look", lambda w: {"state": answers.get(w["pr"], "merged"), "action": "Look yourself."})
    return answers


def check(session="mine"):
    return cli.execute(cli.parser().parse_args(["--project", "demo", "check", session]))


def needs(result):
    return {name: found["need"] for name, found in result["workers"].items()}


@pytest.mark.parametrize(("status", "entry", "more", "need"), [
    ("Active", BUSY, {}, "in_progress"),
    ("Active", BETWEEN_STEPS, {}, "in_progress"),
    ("Active", IDLE, {}, "coordinator"),
    ("Active", None, {}, "coordinator"),
    ("Idle", DIALOG, {"pr": PR}, "needs_you"),
    ("Idle", BUSY, {"pr": PR}, "in_progress"),
    ("Idle", IDLE, {"pr": PR}, "ready"),
    ("Active", IDLE, {"pr": PR}, "ready"),
    ("Blocked", IDLE, {"pr": PR}, "needs_you"),
    ("Idle", QUESTION, {}, "coordinator"),
    ("Idle", QUESTION, {"pr": PR}, "coordinator"),
    ("Active", None, {"backend": "managed", "run": "r", "pr": PR, "updated": ago(days=2)}, "coordinator"),
    ("Lost", None, {}, "coordinator"),
    ("Idle", None, {"pr": PR, "checkpoint": "Reopened by the user in the workers panel."}, "needs_you"),
    ("Reserved", None, {"checkpoint": "Reopened by the user in the workers panel.", "updated": ago(minutes=5)}, "needs_you"),
    ("Active", None, {"backend": "codex", "pr": PR, "updated": ago(minutes=5)}, "in_progress"),
    ("Idle", None, {"backend": "codex", "pr": PR}, "ready"),
    ("Idle", {"kind": "interactive", "status": "busy"}, {"backend": "managed", "harness": "claude", "pr": PR}, "in_progress"),
    ("Idle", None, {}, "unclear"),
    ("Reserved", None, {"updated": ago(minutes=5)}, "in_progress"),
    ("Reserved", None, {"updated": ago(hours=5)}, "coordinator"),
    ("Active", None, {"backend": "managed", "run": "r", "updated": ago(hours=5)}, "in_progress"),
    ("Active", None, {"backend": "managed", "run": "r", "updated": ago(days=2)}, "coordinator"),
    ("Active", None, {"backend": "codex", "updated": ago(hours=5)}, "in_progress"),
    ("Active", None, {"backend": "codex", "updated": ago(days=2)}, "coordinator"),
])
def test_who_has_to_act_next(state, live, github, status, entry, more, need):  # noqa: F811
    create(state, workers=[("one", status, {"address": IDS[0], **more})])
    if entry:
        live.append({"sessionId": IDS[0], "pid": 1, **entry})
    assert needs(check()) == {"one": need}


@pytest.mark.parametrize(("pull", "need"), [
    ("awaiting_review", "needs_you"), ("ready", "needs_you"), ("closed", "needs_you"), ("ci_failing", "coordinator"),
    ("feedback", "coordinator"), ("ci_pending", "in_progress"), ("landing", "in_progress"), ("unknown", "unclear"),
])
def test_an_open_pull_request_decides_for_an_idle_worker(state, live, github, pull, need):  # noqa: F811
    github[PR] = pull
    create(state, workers=[("one", "Review", {"address": IDS[0], "pr": PR})])
    assert needs(check()) == {"one": need}


@pytest.mark.parametrize("status", ["Idle", "Active"])
def test_a_question_about_an_open_pull_request_is_for_the_user(state, live, github, status):  # noqa: F811
    github[PR] = "ready"
    create(state, workers=[("one", status, {"address": IDS[0], "pr": PR})])
    live.append({"sessionId": IDS[0], "pid": 1, **QUESTION})
    assert needs(check()) == {"one": "needs_you"}


def test_a_folder_without_trust_waits_for_the_user(state, live, github, monkeypatch):  # noqa: F811
    monkeypatch.setattr(trust, "missing", lambda w: w["workspace"])
    create(state, workers=[("one", "Reserved", {"workspace": "/x", "updated": ago(minutes=5)}),
                           ("two", "Reserved", {"workspace": "/x", "updated": ago(minutes=5), "backend": "managed",
                                                "made": "worktree", "trust": "asked"}),
                           ("own", "Reserved", {"workspace": "/x", "updated": ago(minutes=5), "backend": "managed",
                                                "trust": "declined"}),
                           ("new", "Reserved", {"workspace": "/x", "updated": ago(seconds=5)})])
    assert needs(check()) == {"one": "needs_you", "two": "needs_you", "own": "in_progress", "new": "in_progress"}


def test_every_state_of_a_pull_request_has_an_answer():
    import inspect
    import re
    states = set(re.findall(r'return "(\w+)"', inspect.getsource(pulls.assess)))
    assert states == set(checkup.PULLS)


def test_a_check_changes_nothing_and_names_the_revision_it_saw(state, live, github):  # noqa: F811
    path = create(state, workers=[("one", "Idle", {"revision": 4}), ("gone", "Resolved")])
    before = path.read_bytes()
    result = check()
    assert result["project"] == "demo" and result["workers"]["one"]["revision"] == 4 and "gone" not in result["workers"]
    assert path.read_bytes() == before
    with pytest.raises(ValueError, match="Another session"):
        check("other")


def test_messages_that_did_not_arrive_come_before_a_merge(state, live, github):  # noqa: F811
    import sqlite3
    path = create(state, workers=[("one", "Idle", {"pr": PR})])
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO messages(worker,kind,body,status) VALUES('one','steer','x','Undelivered')")
    db.close()
    result = check()
    assert needs(result) == {"one": "coordinator"} and result["workers"]["one"]["undelivered"] == 1


@pytest.mark.parametrize(("rollup", "result"), [
    ([("title", "CANCELLED", 1), ("title", "SUCCESS", 2)], "passing"),
    ([("title", "SUCCESS", 2), ("title", "FAILURE", 1)], "passing"),
    ([("title", "SUCCESS", 1), ("title", "FAILURE", 2)], "failing"),
    ([("title", None, 1), ("title", "FAILURE", 2)], "failing"),
    ([("title", "FAILURE", 1), ("title", None, 2)], "pending"),
    ([("title", "FAILURE", 1), ("title", "SUCCESS", 3)], "failing"),
    ([("title", None, 1), ("title", "SUCCESS", 3)], "pending"),
    ([("title", "FAILURE", 1), ("title", "SUCCESS", 5)], "failing"),
    ([("title", "FAILURE", 1), ("title", "SUCCESS", 4)], "failing"),
    ([("same", "FAILURE", 1), ("same", "SUCCESS", 1)], "failing"),
    ([("title", "SUCCESS", 2), ("tests", "FAILURE", 1)], "failing"),
    ([("outside", "FAILURE", None), ("outside", "SUCCESS", None)], "failing"),
])
def test_a_later_run_replaces_a_check_only_for_the_same_event(monkeypatch, rollup, result):
    events = {"1": "pull_request", "2": "pull_request", "3": "push", "5": "pull_request"}  # No answer for run 4.

    def answer(run):
        return {"event": events[run], "workflow_id": 8 if run == "5" else 7}

    monkeypatch.setattr(pulls, "gh", lambda *args: answer(args[-1].rsplit("/", 1)[1]))
    entries = [{"name": name, "workflowName": "CI", "conclusion": conclusion, "status": "COMPLETED" if conclusion else "QUEUED",
                "detailsUrl": f"https://github.com/o/r/actions/runs/{run}/job/9" if run else "https://ci.example.com/9"}
               for name, conclusion, run in rollup]
    assert pulls.checks(pulls.current(entries, "github.com", "o", "r")) == result


@pytest.mark.parametrize("first", [IDLE, BUSY])
def test_a_moved_session_is_found_under_its_new_id(state, live, github, monkeypatch, first):  # noqa: F811
    create(state, workers=[("one", "Active", {"address": IDS[0]})])
    live += [{"sessionId": IDS[0], "pid": 2, **first}, {"sessionId": IDS[1], "pid": 1, **DIALOG}]
    monkeypatch.setattr(sessions, "continuing", lambda session, others: {session, *others})
    assert needs(check()) == {"one": "needs_you"}


def test_an_unfinished_search_for_moved_sessions_is_not_certain(state, live, github, monkeypatch):  # noqa: F811
    def search(session, others):
        sessions.LIMIT.get().incomplete = session == IDS[0] or sessions.LIMIT.get().incomplete
        return {session}

    create(state, workers=[(name, "Idle", {"address": id, "pr": PR}) for name, id in (("a", IDS[0]), ("b", IDS[1]))])
    live += [{"sessionId": id, "pid": 1, **IDLE} for id in IDS[:2]]
    monkeypatch.setattr(sessions, "continuing", search)
    assert needs(check()) == {"a": "unclear", "b": "ready"}


def test_without_claude_code_the_board_stands_and_the_answer_says_so(state, github, monkeypatch):  # noqa: F811
    def fail():
        raise ValueError("Install claude and add it to PATH.")

    monkeypatch.setattr(handoff, "running", fail)
    create(state, workers=[("one", "Active", {"address": IDS[0], "updated": ago(minutes=5)})])
    result = check()
    assert needs(result) == {"one": "in_progress"} and "Install claude" in result["problem"]


@pytest.mark.parametrize("address", ["--web", "https://github.com/o/r/pull/7 --web", "7"])
def test_only_a_plain_pull_request_address_is_looked_up(state, live, monkeypatch, address):  # noqa: F811
    monkeypatch.setattr(pulls, "gh", lambda *args: pytest.fail("Looked up"))
    create(state, workers=[("one", "Review", {"pr": address})])
    assert needs(check()) == {"one": "unclear"}


def test_an_open_question_is_answered_in_the_coordinator():
    worker = {"updated": ago(minutes=5), "status": "Active", "run": None}
    need, reason = checkup.assess(worker, "asking", None, 0, datetime.now(timezone.utc))
    assert need == "needs_you" and "coordinator" in reason and "open" not in reason.split(".")[1].lower()
