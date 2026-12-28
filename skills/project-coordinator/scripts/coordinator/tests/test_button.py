"""The buttons of a display resolve and reopen workers without the coordinator, and never at the cost of work."""
import json
import os
from pathlib import Path
import sqlite3
import sys

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
from coordinator import board, button, cli, handoff
from test_coordinator import HANDED, call, cloned, git  # noqa: F401  (fixtures)


@pytest.fixture
def claude(monkeypatch):
    """Stands for Claude Code: the sessions it lists, and what was stopped."""
    class Claude:
        live, stopped = [], []

        def run(self, *args):
            if args[0] == "stop":
                self.stopped.append(args[1])
                self.live = [entry for entry in self.live if entry["kind"] != "background"]
            return json.dumps([{"id": HANDED[:8], "sessionId": HANDED, "pid": 7, **entry} for entry in self.live])

    fake = Claude()
    fake.stopped = []
    monkeypatch.setattr(handoff, "claude", fake.run)
    return fake


@pytest.fixture
def tree(call, cloned):  # noqa: F811
    """The worktree of the worker fix, which is now a Claude session that the board holds as Active."""
    with sqlite3.connect(Path(call("status")["directory"]) / "board.sqlite3") as db:
        db.execute("UPDATE workers SET backend='claude', harness='claude', address=?, status='Active'", (HANDED,))
    return cloned[2]


def press(call, action, name="fix", session="primary"):  # noqa: F811
    revision = call("status", name)["workers"][0]["revision"]
    return call("button", action, session, name, str(revision), owner="")


def status(call, name="fix"):  # noqa: F811
    return call("status", name)["workers"][0]


IDLE = {"kind": "background", "status": "idle", "state": "done"}


def test_resolve_ends_the_process_and_removes_the_worktree(call, tree, claude):  # noqa: F811
    (tree / ".gitignore").write_text("node_modules/\n*.pyc\n", encoding="utf-8")
    git("-C", tree, "add", ".")
    git("-C", tree, "commit", "-q", "-m", "ignore")
    (tree / "node_modules").mkdir()
    (tree / "node_modules" / "x.js").write_text("", encoding="utf-8")
    (tree / "a.pyc").write_text("", encoding="utf-8")
    claude.live = [IDLE]
    assert press(call, "resolve") == {"resolved": "fix"}
    assert claude.stopped == [HANDED[:8]] and not tree.exists() and not handoff.is_opening(HANDED)
    w = status(call)
    assert w["status"] == "Resolved" and w["checkpoint"].startswith("Resolved by the user in the workers panel.\nLast report:\nMerged")


@pytest.mark.parametrize("entry", [
    {"kind": "background", "status": "busy", "state": "working"},
    {"kind": "background", "status": "idle", "state": "working"},
    {"kind": "interactive", "status": "busy"},
])
def test_a_working_worker_is_left_alone(call, tree, claude, entry):  # noqa: F811
    claude.live = [entry]
    with pytest.raises(ValueError, match="working or waits"):
        press(call, "resolve")
    assert not claude.stopped and tree.exists() and status(call)["status"] == "Active"
    assert not handoff.is_opening(HANDED)


def test_an_open_session_keeps_its_worktree(call, tree, claude):  # noqa: F811
    claude.live = [{"kind": "interactive", "status": "idle"}]
    assert press(call, "resolve") == {"resolved": "fix", "kept": "its session is still open", "workspace": str(tree)}
    assert tree.exists() and status(call)["status"] == "Resolved"


@pytest.mark.parametrize(("name", "ignored", "reason"), [
    ("notes.txt", "", "uncommitted changes"), (".env", ".env\n", "may be yours: .env"), ("local/dist", "local/\n", "yours: local/"),
])
def test_files_that_are_nowhere_else_keep_the_worktree(call, tree, claude, name, ignored, reason):  # noqa: F811
    (tree / ".gitignore").write_text(ignored, encoding="utf-8")
    git("-C", tree, "add", ".")
    git("-C", tree, "commit", "-q", "-m", "ignore")
    (tree / name).parent.mkdir(exist_ok=True)
    (tree / name).write_text("mine", encoding="utf-8")
    assert reason in press(call, "resolve")["kept"]
    assert (tree / name).read_text(encoding="utf-8") == "mine" and status(call)["status"] == "Resolved"


def test_detached_and_shared_worktrees_stay(call, tree, claude):  # noqa: F811
    call("reserve", "next", "codex", "Follow-up", "Pending", "--workspace", str(tree))
    assert press(call, "resolve")["kept"] == "another worker uses it"
    with pytest.raises(ValueError, match="uses its folder|has not started"):
        press(call, "resolve", "next")
    call("resolve", "next", "Not needed")
    press(call, "reopen")
    git("-C", tree, "checkout", "-q", "--detach")
    assert press(call, "resolve")["kept"] == "it is not on a branch"


def test_only_the_worker_that_the_user_saw(call, tree, claude):  # noqa: F811
    revision = str(status(call)["revision"])
    call("record", "fix", revision, "Blocked", "Needs a decision")
    with pytest.raises(ValueError, match="just changed"):
        call("button", "resolve", "primary", "fix", revision)
    with pytest.raises(ValueError, match="Another session"):
        press(call, "resolve", session="else")
    with pytest.raises(ValueError, match="not resolved"):
        press(call, "reopen")
    assert status(call)["status"] == "Blocked"


def test_a_change_while_the_process_ends_wins(call, tree, claude, monkeypatch):  # noqa: F811
    real = cli.worktrees.locate

    def slow(*args):
        call("record", "fix", str(status(call)["revision"]), "Blocked", "Needs a decision")
        return real(*args)

    monkeypatch.setattr(cli.worktrees, "locate", slow)
    with pytest.raises(ValueError, match="just changed"):
        press(call, "resolve")
    assert status(call)["status"] == "Blocked" and tree.exists()


def test_a_moved_coordinator_still_owns_its_board(call, tree, claude, monkeypatch):  # noqa: F811
    monkeypatch.setattr(button.sessions, "moved", lambda old, new: (old, new) == ("primary", "later"))
    assert press(call, "resolve", session="later")["resolved"] == "fix"


def test_a_running_managed_turn_and_other_native_sessions_are_refused(call, tree, claude):  # noqa: F811
    path = Path(call("status")["directory"]) / "board.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("UPDATE workers SET backend='managed', harness='codex', run='r', status='Active'")
    with pytest.raises(ValueError, match="still working"):
        press(call, "resolve")
    with sqlite3.connect(path) as db:
        db.execute("UPDATE workers SET backend='codex', run=NULL, status='Idle'")
    with pytest.raises(ValueError, match="Ask it to resolve"):
        press(call, "resolve")
    with sqlite3.connect(path) as db:
        db.execute("UPDATE workers SET backend='managed'")
    assert press(call, "resolve") == {"resolved": "fix"}


def test_reopen_undoes_resolve(call, tree, claude):  # noqa: F811
    git("-C", tree, "commit", "-q", "--allow-empty", "-m", "unmerged")
    head = git("-C", tree, "rev-parse", "HEAD")
    press(call, "resolve")
    assert not tree.exists()
    assert press(call, "reopen") == {"reopened": "fix"}
    w = status(call)
    assert git("-C", tree, "rev-parse", "HEAD") == head and git("-C", tree, "branch", "--show-current") == "default/fix"
    assert (w["status"], w["address"], w["pr"]) == ("Stopped", HANDED, "https://github.com/o/r/pull/1")
    assert w["checkpoint"].startswith("Reopened by the user in the workers panel. Its worktree is back on default/fix.")


def test_reopen_starts_a_new_branch_when_the_old_one_is_gone(call, cloned, tree, claude):  # noqa: F811
    press(call, "resolve")
    git("-C", cloned[1], "branch", "-D", "default/fix")
    assert press(call, "reopen") == {"reopened": "fix", "branch": "default/fix-2"}
    assert "a new branch from origin/main" in status(call)["checkpoint"] and status(call)["pr"] is None


def test_a_changed_skill_does_not_block_the_user(call, tree, claude, monkeypatch):  # noqa: F811
    monkeypatch.setattr(board.skill, "fingerprint", lambda: "new")
    assert press(call, "resolve")["resolved"] == "fix"


@pytest.mark.skipif(os.name != "nt", reason="Only Windows opens console windows.")
def test_git_opens_no_window(monkeypatch):
    seen = {}
    monkeypatch.setattr(cli.worktrees.subprocess, "run", lambda *args, **options: seen.update(options) or type(
        "Done", (), {"returncode": 0, "stdout": ""}))
    cli.worktrees.git(".", "status")
    assert seen["creationflags"] == cli.worktrees.subprocess.CREATE_NO_WINDOW
