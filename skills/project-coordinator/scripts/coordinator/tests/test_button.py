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
    assert claude.stopped == [HANDED[:8]] and not tree.exists() and not (tree.parent.parent / button.REMOVED).exists()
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
    ("notes.txt", "", "uncommitted changes"), (".env", ".env\n", "may be yours: .env"), ("local/x", "local/\n", "yours: local/"),
    ("dist/notes.txt", "dist/\n", "yours: dist/"),
])
def test_files_that_are_nowhere_else_keep_the_worktree(call, tree, claude, name, ignored, reason):  # noqa: F811
    (tree / ".gitignore").write_text(ignored, encoding="utf-8")
    git("-C", tree, "add", ".")
    git("-C", tree, "commit", "-q", "-m", "ignore")
    git("-C", tree, "config", "status.showUntrackedFiles", "no")
    (tree / name).parent.mkdir(exist_ok=True)
    (tree / name).write_text("mine", encoding="utf-8")
    assert reason in press(call, "resolve")["kept"]
    assert (tree / name).read_text(encoding="utf-8") == "mine" and status(call)["status"] == "Resolved"


def test_detached_and_shared_worktrees_stay(call, tree, claude):  # noqa: F811
    call("reserve", "next", "codex", "Follow-up", "Pending", "--workspace", str(tree))
    assert press(call, "resolve")["kept"] == "another worker uses it"
    with pytest.raises(ValueError, match="has not started"):
        press(call, "resolve", "next")
    with pytest.raises(ValueError, match="uses its folder"):
        press(call, "reopen")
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


def test_reopen_brings_back_a_deleted_folder_without_a_repository(call, tree, claude):  # noqa: F811
    folder = Path(call("status")["settings"]["worktree_root"]) / "default" / "no-repository" / "fix"
    folder.mkdir(parents=True)
    with sqlite3.connect(Path(call("status")["directory"]) / "board.sqlite3") as db:
        db.execute("UPDATE workers SET workspace=?, made='folder' WHERE name='fix'", (str(folder.resolve()),))
    press(call, "resolve")
    folder.rmdir()
    assert press(call, "reopen") == {"reopened": "fix"} and folder.is_dir()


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


def test_hidden_edits_keep_the_worktree(call, tree, claude):  # noqa: F811
    (tree / "settings").write_text("shared", encoding="utf-8")
    git("-C", tree, "add", ".")
    git("-C", tree, "commit", "-q", "-m", "settings")
    git("-C", tree, "update-index", "--skip-worktree", "settings")
    (tree / "settings").write_text("mine", encoding="utf-8")
    assert "pass over changes" in press(call, "resolve")["kept"] and tree.exists()


def test_a_folder_marked_as_a_cache_goes(call, tree, claude):  # noqa: F811
    (tree / ".gitignore").write_text("target/\n", encoding="utf-8")
    git("-C", tree, "add", ".")
    git("-C", tree, "commit", "-q", "-m", "ignore")
    (tree / "target").mkdir()
    (tree / "target" / "CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55", encoding="utf-8")
    (tree / "target" / "locked").write_text("", encoding="utf-8")
    (tree / "target" / "locked").chmod(0o400)
    assert press(call, "resolve") == {"resolved": "fix"} and not list(tree.parent.iterdir())


def test_a_folder_in_use_stays_whole(call, tree, claude, monkeypatch):  # noqa: F811
    def held(*args):
        raise PermissionError("in use")

    monkeypatch.setattr(button.os, "rename", held)
    monkeypatch.setattr(button, "RENAME_SECONDS", 0)
    assert press(call, "resolve")["kept"] == "a program still uses it"
    assert git("-C", tree, "branch", "--show-current") == "default/fix"
    monkeypatch.undo()


def test_a_refusal_by_git_puts_the_folder_back(call, cloned, tree, claude):  # noqa: F811
    git("-C", cloned[1], "worktree", "lock", tree)
    assert "could not be removed" in press(call, "resolve")["kept"]
    assert git("-C", tree, "branch", "--show-current") == "default/fix"


def test_a_moved_session_is_found(call, tree, claude, monkeypatch):  # noqa: F811
    later = "0123abcd-1111-4222-8333-555555555555"
    monkeypatch.setattr(button.sessions, "continuing", lambda old, others: [other for other in others if other == later])
    claude.live = [{**IDLE, "sessionId": later, "status": "busy"}]
    with pytest.raises(ValueError, match="working or waits"):
        press(call, "resolve")
    claude.live = [{**IDLE, "sessionId": later}]
    assert press(call, "resolve") == {"resolved": "fix"} and claude.stopped


def test_work_that_arrives_before_the_stop_wins(call, tree, claude, monkeypatch):  # noqa: F811
    claude.live = [IDLE]
    real = handoff.mark

    def late(address):
        call("record", "fix", str(status(call)["revision"]), "Active", "More work")
        real(address)

    monkeypatch.setattr(handoff, "mark", late)
    with pytest.raises(ValueError, match="just changed"):
        press(call, "resolve")
    assert not claude.stopped and tree.exists()


def test_a_reopen_that_comes_too_late_leaves_nothing_behind(call, cloned, tree, claude, monkeypatch):  # noqa: F811
    press(call, "resolve")
    git("-C", cloned[1], "branch", "-D", "default/fix")

    def fail(*args):
        raise ValueError("It has just changed.")

    with monkeypatch.context() as patch:
        patch.setattr(button.board, "reopen", fail)
        with pytest.raises(ValueError, match="just changed"):
            press(call, "reopen")
    assert not tree.exists()
    assert press(call, "reopen")["branch"] == "default/fix-2"


def test_undelivered_messages_are_counted(call, tree, claude):  # noqa: F811
    with sqlite3.connect(Path(call("status")["directory"]) / "board.sqlite3") as db:
        db.execute("INSERT INTO messages(worker,kind,body,status) VALUES('fix','steer','x','Undelivered')")
    assert press(call, "resolve")["undelivered"] == 1


def test_a_second_reopen_does_not_undo_the_first(call, tree, claude, monkeypatch):  # noqa: F811
    press(call, "resolve")
    real = button.board.reopen

    def overtaken(db, *args):
        db.rollback()
        with monkeypatch.context() as patch:
            patch.setattr(button.board, "reopen", real)
            press(call, "reopen")
        raise ValueError("It has just changed.")

    with monkeypatch.context() as patch:
        patch.setattr(button.board, "reopen", overtaken)
        with pytest.raises(ValueError, match="just changed"):
            press(call, "reopen")
    assert tree.exists() and status(call)["status"] == "Stopped"


def test_a_file_saved_at_the_last_moment_is_kept(call, tree, claude, monkeypatch):  # noqa: F811
    real = os.rename

    def late(old, new):
        if not (Path(old) / "late.txt").exists():
            (Path(old) / "late.txt").write_text("mine", encoding="utf-8")
        real(old, new)

    with monkeypatch.context() as patch:
        patch.setattr(button.os, "rename", late)
        assert press(call, "resolve")["kept"] == "it has uncommitted changes"
    assert (tree / "late.txt").exists() and git("-C", tree, "branch", "--show-current") == "default/fix"


def test_the_cleanup_touches_only_its_own_folder(call, tree, claude):  # noqa: F811
    mine = tree.parent / ".other.removed-backup"
    mine.mkdir()
    (mine / "notes").write_text("mine", encoding="utf-8")
    left = tree.parent.parent / button.REMOVED / f"earlier-1{button.DELETABLE}"
    left.mkdir(parents=True)
    unfinished = left.with_name("other-2")
    unfinished.mkdir()
    assert press(call, "resolve") == {"resolved": "fix"}
    assert (mine / "notes").exists() and [path.name for path in left.parent.iterdir()] == ["other-2"]


def test_a_folder_that_cannot_go_back_is_kept_and_named(call, tree, claude, monkeypatch):  # noqa: F811
    real = os.rename

    def held(old, new):
        if button.REMOVED in str(old):
            raise PermissionError("in use")
        (Path(old) / "late.txt").write_text("mine", encoding="utf-8")
        real(old, new)

    with monkeypatch.context() as patch:
        patch.setattr(button.os, "rename", held)
        patch.setattr(button, "RENAME_SECONDS", 0)
        kept = press(call, "resolve")["kept"]
    stranded = Path(kept.partition("Its files are now in ")[2])
    assert (stranded / "late.txt").exists()
    press(call, "reopen")
    assert press(call, "resolve") == {"resolved": "fix"} and (stranded / "late.txt").exists()


def test_a_refused_reopen_spares_a_folder_that_another_worker_reserved(call, tree, claude, monkeypatch):  # noqa: F811
    press(call, "resolve")

    def overtaken(db, *args):
        db.rollback()
        call("reserve", "next", "codex", "Follow-up", "Pending", "--workspace", str(tree))
        raise ValueError("It has just changed.")

    with monkeypatch.context() as patch:
        patch.setattr(button.board, "reopen", overtaken)
        with pytest.raises(ValueError, match="just changed"):
            press(call, "reopen")
    assert tree.exists()


def test_a_session_that_opens_during_the_stop_keeps_the_worktree(call, tree, claude, monkeypatch):  # noqa: F811
    claude.live = [IDLE]
    real = handoff.release

    def opened(session):
        answer = real(session)
        claude.live = [{"kind": "interactive", "status": "idle"}]
        return answer

    monkeypatch.setattr(handoff, "release", opened)
    assert press(call, "resolve")["kept"] == "its session is still open" and tree.exists()


def test_a_history_that_cannot_be_read_is_not_taken_for_closed(call, tree, claude, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    folder = tmp_path / "config" / "projects" / "x"
    (folder / f"{HANDED}.jsonl").mkdir(parents=True)  # Opening it fails, as with a locked file.
    claude.live = [{**IDLE, "sessionId": "0123abcd-1111-4222-8333-555555555555"}]
    with pytest.raises(ValueError, match="could not be told"):
        press(call, "resolve")

    def denied(path):
        raise PermissionError(path)

    with monkeypatch.context() as patch:
        patch.setattr(button.sessions.os, "scandir", denied)
        with pytest.raises(ValueError, match="could not be told"):
            press(call, "resolve")
    assert tree.exists()


def test_a_cache_tag_needs_its_signature(call, tree, claude):  # noqa: F811
    (tree / ".gitignore").write_text("dist/\n", encoding="utf-8")
    git("-C", tree, "add", ".")
    git("-C", tree, "commit", "-q", "-m", "ignore")
    (tree / "dist").mkdir()
    (tree / "dist" / "CACHEDIR.TAG").touch()
    assert "yours: dist/" in press(call, "resolve")["kept"]


def test_the_mark_for_opening_is_respected_and_only_its_own_is_cleared(call, tree, claude, monkeypatch):  # noqa: F811
    handoff.mark(HANDED)
    with pytest.raises(ValueError, match="may be opening"):
        press(call, "resolve")
    handoff.unmark(handoff.marker(HANDED))
    claude.live = [IDLE]
    press(call, "resolve")
    assert not handoff.is_opening(HANDED)
    press(call, "reopen")
    claude.live = [IDLE]
    real = cli.worktrees.locate

    def opened(*args):
        later = handoff.marker(HANDED).stat().st_mtime + 1
        os.utime(handoff.marker(HANDED), (later, later))
        return real(*args)

    monkeypatch.setattr(cli.worktrees, "locate", opened)
    press(call, "resolve")
    assert handoff.is_opening(HANDED)
