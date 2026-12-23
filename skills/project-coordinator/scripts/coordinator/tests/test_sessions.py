"""Follow a session that was moved to the background to its earlier IDs."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from coordinator import adapters, board, cli, sessions, view


def sid(number):
    return f"{number:08x}-1111-4222-8333-444444444444"


@pytest.fixture
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    return tmp_path / "config"


def job(config, number, content):
    """The record Claude Code keeps of a background session. Bytes are written as they are."""
    folder = config / "jobs" / sid(number)[:8]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "state.json").write_bytes(content if isinstance(content, bytes) else json.dumps(content).encode())


def moved(config, number, previous):
    job(config, number, {"sessionId": sid(number), "movedFromSessionId": previous, "interactiveLineage": True})


def test_session_that_never_moved(config):
    assert sessions.ancestors(sid(1)) == []


def test_every_earlier_id_newest_first(config):
    moved(config, 3, sid(2))
    moved(config, 2, sid(1))
    assert sessions.ancestors(sid(3)) == [sid(2), sid(1)]


def test_default_folder_is_in_the_home_folder(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    moved(tmp_path / ".claude", 2, sid(1))
    assert sessions.ancestors(sid(2)) == [sid(1)]


def test_loop_ends(config):
    moved(config, 1, sid(2))
    moved(config, 2, sid(1))
    assert sessions.ancestors(sid(1)) == [sid(2)]


def test_long_chain_is_bounded(config):
    for number in range(1, 40):
        moved(config, number, sid(number - 1))
    assert sessions.ancestors(sid(39)) == [sid(number) for number in range(38, 38 - sessions.MOVE_LIMIT, -1)]


@pytest.mark.parametrize("content", [
    b"", b"{", b"\xff\xfe", b"[]", b"null", b"7", b"[" * 100_000, {}, {"movedFromSessionId": None},
    {"movedFromSessionId": 7}, {"movedFromSessionId": [sid(1)]}, {"movedFromSessionId": "../../x"},
    {"movedFromSessionId": sid(1) + "\n"}, {"movedFromSessionId": sid(1).upper().replace("0", "A")},
], ids=lambda content: repr(content)[:40])
def test_unusable_record_means_no_earlier_id(config, content):
    job(config, 2, content)
    assert sessions.ancestors(sid(2)) == []


def test_record_that_cannot_be_opened(config):
    (config / "jobs" / sid(2)[:8] / "state.json").mkdir(parents=True)
    assert sessions.ancestors(sid(2)) == []


@pytest.mark.parametrize("session", ["", "mine", "../../../x", sid(2)[:8], sid(2) + "/.."])
def test_id_is_checked_before_a_path_is_built(config, monkeypatch, session):
    monkeypatch.setattr(sessions, "moved_from", lambda found: pytest.fail(f"looked up {found!r}"))
    assert sessions.ancestors(session) == []


def test_fork_is_not_a_move(config):
    """A fork names its source in other ways."""
    job(config, 2, {"sessionId": sid(2), "forkParentSessionId": sid(1), "resumeSessionId": sid(1),
                    "interactiveLineage": True})
    transcript = config / "projects" / "work" / f"{sid(2)}.jsonl"
    transcript.parent.mkdir(parents=True)
    transcript.write_text(json.dumps({"type": "derived-from", "via": "fork", "sessionId": sid(1)}), encoding="utf-8")
    assert sessions.ancestors(sid(2)) == []


def create(state, project, owner):
    folder = state / project
    folder.mkdir(mode=0o700, parents=True)
    with closing(sqlite3.connect(folder / "board.sqlite3")) as db:
        db.row_factory = sqlite3.Row
        board.upgrade(db)
        db.execute("INSERT INTO owner VALUES(1,?,'claude')", (owner,))
        db.commit()
    return folder / "board.sqlite3"


def test_view_finds_the_board_of_a_moved_session_and_leaves_its_owner(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    path = create(tmp_path / "state", "demo", sid(1))
    before = path.read_bytes()
    moved(config, 3, sid(2))
    moved(config, 2, sid(1))
    assert view.workers(sid(3))["board"]["project"] == "demo"
    assert view.workers(sid(4)) == {"board": None}
    assert path.read_bytes() == before


def test_view_prefers_the_latest_id_that_owns_a_board(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "current", sid(2))
    create(tmp_path / "state", "earlier", sid(1))
    moved(config, 2, sid(1))
    result = view.workers(sid(2))
    assert result["board"]["project"] == "current" and "other_projects" not in result


@pytest.fixture
def running(monkeypatch):
    """The sessions that Claude Code lists as running, by number and name."""
    listed = []
    monkeypatch.setattr(adapters, "binary", lambda name: name)
    monkeypatch.setattr(adapters, "probe", lambda *args: json.dumps(
        [{"sessionId": sid(number), "name": name} for number, name in listed] + [{"id": "no-session-yet"}]))
    return listed


def test_locate_finds_a_renamed_and_a_moved_session(config, running):
    running[:] = [(1, "lead"), (7, "other")]
    assert sessions.locate(sid(1))["to"] == "lead"
    moved(config, 2, sid(1))
    running[:] = [(2, "lead-2"), (7, "other")]
    assert sessions.locate(sid(1)) == {"to": "lead-2", "session": sid(2)}


@pytest.mark.parametrize("listed", [[], [(7, "other")], [(1, None)], [(1, "lead"), (7, "lead")]])
def test_locate_never_guesses(config, running, listed):
    running[:] = listed
    found = sessions.locate(sid(1))
    assert found["to"] is None and "final message" in found["reason"]


def test_locate_prefers_the_newest_of_a_chain(config, running):
    moved(config, 2, sid(1))
    moved(config, 3, sid(2))
    running[:] = [(1, "old"), (2, "older"), (3, "lead")]
    assert sessions.locate(sid(1))["to"] == "lead"


def test_fork_does_not_take_the_project(config):
    job(config, 2, {"sessionId": sid(2), "forkParentSessionId": sid(1), "interactiveLineage": True})
    assert sessions.ancestors(sid(2)) == []


def test_locate_refuses_two_successors(config, running):
    moved(config, 2, sid(1))
    moved(config, 3, sid(1))
    running[:] = [(2, "a"), (3, "b")]
    assert sessions.locate(sid(1))["to"] is None


def test_moved_coordinator_keeps_its_project(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "private")
    monkeypatch.setattr(board, "legacy_home", lambda: tmp_path / "legacy-cache")

    def call(number, *args):
        return cli.execute(cli.parser().parse_args(["--root", str(tmp_path), "--owner", sid(number), *args]))

    call(1, "init", "claude")
    call(1, "reserve", "one", "claude", "Fix", "Pending")
    with pytest.raises(ValueError, match="Already owned"):
        call(2, "init", "claude")
    moved(config, 2, sid(1))
    with pytest.raises(ValueError, match="Run init"):
        call(2, "config")
    back = call(2, "init", "claude")
    assert back["owner"]["session"] == sid(2) and [w["name"] for w in back["workers"]] == ["one"]
    with pytest.raises(ValueError, match="mismatch"):
        call(1, "config")


def test_worker_is_told_how_to_follow_a_move(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", sid(1))
    assert f"locate {sid(1)}" in adapters.route({"backend": "claude"})
    monkeypatch.setattr(adapters.sys, "executable", "/odd$/python")
    assert "locate" not in adapters.route({"backend": "claude"})
