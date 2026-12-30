"""One look at every open worker says what it needs next, and changes nothing."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
from coordinator import checkup, cli, handoff, pulls, sessions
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


def test_a_question_about_an_open_pull_request_is_for_the_user(state, live, github):  # noqa: F811
    github[PR] = "ready"
    create(state, workers=[("one", "Idle", {"address": IDS[0], "pr": PR})])
    live.append({"sessionId": IDS[0], "pid": 1, **QUESTION})
    assert needs(check()) == {"one": "needs_you"}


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
    ([("title", "CANCELLED", "10:00"), ("title", "SUCCESS", "10:01")], "passing"),
    ([("title", "SUCCESS", "10:01"), ("title", "FAILURE", "10:00")], "passing"),
    ([("title", "SUCCESS", "10:00"), ("title", "FAILURE", "10:01")], "failing"),
    ([("title", "FAILURE", "10:00"), ("title", None, None)], "pending"),
    ([("title", "SUCCESS", "10:01"), ("tests", "FAILURE", "10:00")], "failing"),
])
def test_only_the_last_run_of_a_check_counts(rollup, result):
    assert pulls.checks([{"name": name, "workflowName": "CI", "conclusion": conclusion, "startedAt": at,
                          "status": "COMPLETED" if conclusion else "QUEUED"} for name, conclusion, at in rollup]) == result


def test_a_moved_session_is_found_under_its_new_id(state, live, github, monkeypatch):  # noqa: F811
    create(state, workers=[("one", "Active", {"address": IDS[0]})])
    live += [{"sessionId": IDS[0], "pid": 2, **IDLE}, {"sessionId": IDS[1], "pid": 1, **BUSY}]
    monkeypatch.setattr(sessions, "continuing", lambda session, others: {session, *others})
    assert needs(check()) == {"one": "in_progress"}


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
