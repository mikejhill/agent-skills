"""Follow a session that was moved to the background to its earlier IDs."""
from contextlib import closing
import json
import os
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
    b"", b"{", b"\xff\xfe", b"[]", b"null", b"7", b"[" * 100_000, {}, {"sessionId": sid(2)},
    *({"sessionId": sid(2), "movedFromSessionId": previous} for previous in (
        None, 7, [sid(1)], "../../x", sid(1) + "\n", sid(1).upper().replace("0", "A"))),
    {"movedFromSessionId": sid(1)}, {"sessionId": sid(2)[:8] + sid(1)[8:-1] + "5", "movedFromSessionId": sid(1)},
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


def transcript(config, number, *lines):
    path = config / "projects" / "work" / f"{sid(number)}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join((line if isinstance(line, bytes) else json.dumps(line).encode()) + b"\n" for line in lines))


def continued(number, following):
    return {"type": "continued-in", "sessionId": sid(number), "continuedInSessionId": following}


def test_every_later_id_oldest_first(config):
    transcript(config, 1, {"type": "user"}, continued(1, sid(2)), {"type": "cost-state"})
    transcript(config, 2, continued(2, sid(3)))
    transcript(config, 3, {"type": "user"})
    assert sessions.continued_in(sid(1)) == [sid(2), sid(3)]


def test_last_move_counts_and_a_loop_ends(config):
    transcript(config, 1, continued(1, sid(9)), continued(1, sid(2)))
    transcript(config, 2, continued(2, sid(1)))
    assert sessions.continued_in(sid(1)) == [sid(2)]


def test_old_session_that_was_resumed_after_its_move(config):
    """Its own ID still owns the board, and the ID it moved to stays a later one of the same conversation."""
    transcript(config, 1, continued(1, sid(2)), *[{"type": "user", "text": "more"}] * 50)
    assert sessions.continued_in(sid(1)) == [sid(2)]


@pytest.mark.parametrize("block", range(1, 400, 7))
def test_record_across_blocks(config, monkeypatch, block):
    monkeypatch.setattr(sessions, "BLOCK", block)
    transcript(config, 1, {"type": "user"}, continued(1, sid(2)), {"type": "user", "text": "x" * 100})
    assert sessions.continued_in(sid(1)) == [sid(2)]


def test_transcript_over_the_limit_is_read_from_its_end(config, monkeypatch):
    monkeypatch.setattr(sessions, "BLOCK", 100)
    monkeypatch.setattr(sessions, "TRANSCRIPT_LIMIT", 1000)
    transcript(config, 1, continued(1, sid(2)), b"x" * 2000)
    transcript(config, 3, b"x" * 2000, continued(3, sid(4)))
    assert (sessions.continued_in(sid(1)), sessions.continued_in(sid(3))) == ([], [sid(4)])


@pytest.mark.parametrize("line", [
    b'{"type":"continued-in"', b'["continued-in"]', b'"continued-in"', {"type": "continued-in"}, continued(1, None),
    continued(1, 7), continued(1, "../../x"), continued(3, sid(2)),
    {"type": "continued-in", "continuedInSessionId": sid(2)},
    {**continued(1, sid(2)), "type": "user", "x": "continued-in"}, {"type": "user", "text": json.dumps(continued(1, sid(2)))},
], ids=lambda line: repr(line)[:40])
def test_unusable_line_means_no_later_id(config, line):
    transcript(config, 1, line)
    assert sessions.continued_in(sid(1)) == []


@pytest.mark.parametrize("session", ["", "mine", "*", "../../x"])
def test_owner_is_checked_before_a_path_is_built(config, monkeypatch, session):
    monkeypatch.setattr(sessions, "next_id", lambda found: pytest.fail(f"looked up {found!r}"))
    assert sessions.continued_in(session) == []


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


@pytest.mark.parametrize("record", ["job", "transcript"])
def test_locate_follows_every_move_by_either_record(config, running, record):
    for number in (1, 2):
        if record == "job":
            moved(config, number + 1, sid(number))
        else:
            transcript(config, number, continued(number, sid(number + 1)))
    running[:] = [(3, "lead"), (7, "other")]
    assert sessions.locate(sid(1))["to"] == "lead"


def test_resumed_session_that_moved_again_has_two_successors(config, running):
    transcript(config, 1, continued(1, sid(2)), continued(1, sid(3)))
    running[:] = [(2, "owner"), (3, "copy")]
    assert sessions.locate(sid(1))["to"] is None
    running[:] = [(2, "owner")]
    assert sessions.locate(sid(1))["to"] == "owner"


def test_moves_recorded_in_different_places(config):
    transcript(config, 1, continued(1, sid(2)))
    moved(config, 3, sid(2))
    assert sessions.moved(sid(1), sid(3)) and not sessions.moved(sid(3), sid(1))
    assert not sessions.moved(sid(1), sid(1))


def test_locate_refuses_when_the_earlier_session_was_resumed(config, running):
    transcript(config, 1, continued(1, sid(2)))
    running[:] = [(1, "again"), (2, "lead")]
    assert sessions.locate(sid(1))["to"] is None


def test_locate_refuses_two_successors(config, running):
    moved(config, 2, sid(1))
    moved(config, 3, sid(1))
    running[:] = [(2, "a"), (3, "b")]
    assert sessions.locate(sid(1))["to"] is None


def test_moved_coordinator_keeps_its_project(config, running, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "private")
    monkeypatch.setattr(board, "legacy_home", lambda: tmp_path / "legacy-cache")

    def call(number, *args):
        return cli.execute(cli.parser().parse_args(["--root", str(tmp_path), "--owner", sid(number), *args]))

    call(1, "init", "claude")
    call(1, "reserve", "one", "claude", "Fix", "Pending")
    with pytest.raises(ValueError, match="Already owned"):
        call(2, "init", "claude")
    transcript(config, 1, continued(1, sid(2)))
    running[:] = [(1, "again"), (2, "lead")]
    with pytest.raises(ValueError, match="another session of it runs"):
        call(2, "init", "claude")
    transcript(config, 2, continued(2, sid(3)))
    running[:] = [(2, "again"), (3, "lead")]  # Not the owner's ID, but the same conversation.
    with pytest.raises(ValueError, match="another session of it runs"):
        call(3, "init", "claude")
    running[:] = [(2, "lead")]
    with pytest.raises(ValueError, match="Run init"):
        call(2, "config")
    back = call(2, "init", "claude")
    assert back["owner"]["session"] == sid(2) and [w["name"] for w in back["workers"]] == ["one"]
    with pytest.raises(ValueError, match="mismatch"):
        call(1, "config")


def test_locate_follows_the_owner_of_the_board(config, running, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "private")
    monkeypatch.setattr(board, "legacy_home", lambda: tmp_path / "legacy-cache")

    def call(*args):
        return cli.execute(cli.parser().parse_args(["--root", str(tmp_path), *args]))

    transcript(config, 1, continued(1, sid(2)), continued(1, sid(3)))
    running[:] = [(3, "copy")]
    assert call("locate", sid(1))["to"] == "copy"  # No board to ask.
    call("--owner", sid(2), "init", "claude")
    assert call("locate", sid(1))["to"] == "copy"  # No project named, so no board is asked.
    assert call("--project", "default", "locate", sid(1))["to"] is None  # The copy does not own the project.
    running[:] = [(3, "copy"), (9, "next")]
    call("--owner", sid(9), "init", "claude", "--replace", sid(2))
    assert call("--project", "default", "locate", sid(1))["to"] == "next"
    call("--owner", "made-up", "--project", "other", "init", "claude")
    assert call("--project", "other", "locate", sid(3))["to"] == "copy"
    call("--owner", "codex-thread", "--project", "other", "init", "codex", "--replace", "made-up")
    found = call("--project", "other", "locate", sid(3))  # Codex took over: the earlier session still runs.
    assert found["to"] is None and "not a Claude Code session" in found["reason"]


def test_an_empty_project_slug_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "private")
    for command in (["init", "claude"], ["locate", sid(1)]):
        with pytest.raises(ValueError, match="project slug"):
            cli.execute(cli.parser().parse_args(["--project", "", "--owner", sid(1), *command]))
    assert not (tmp_path / "private" / "default").exists()


def test_worker_is_told_how_to_follow_a_move(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", sid(1))
    assert f"--project web locate {sid(1)}" in adapters.route({"backend": "claude"}, "web")
    for path in ("/odd$/python", "/o'neil/python"):
        monkeypatch.setattr(adapters.sys, "executable", path)
        text = adapters.route({"backend": "claude"}, "web")
        assert "locate" not in text and "Run claude agents --json" in text and "sessionId" in text


def test_old_session_keeps_its_board_after_a_move(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "demo", sid(1))
    transcript(config, 1, continued(1, sid(2)))
    assert view.workers(sid(1))["board"]["project"] == "demo"


def test_view_finds_the_board_after_the_first_turn(config, tmp_path, monkeypatch):
    """That turn drops movedFromSessionId from the session's own record."""
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "demo", sid(1))
    create(tmp_path / "state", "other", sid(7))
    transcript(config, 1, continued(1, sid(2)))
    transcript(config, 2, continued(2, sid(3)))
    job(config, 3, {"sessionId": sid(3), "state": "working"})
    assert view.workers(sid(3))["board"]["project"] == "demo"
    assert view.workers(sid(4)) == {"board": None}
    create(tmp_path / "state", "own", sid(3))
    assert view.workers(sid(3))["board"]["project"] == "own"


def test_view_follows_moves_recorded_in_different_places(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "earlier", sid(1))
    transcript(config, 1, continued(1, sid(2)))
    moved(config, 3, sid(2))
    assert view.workers(sid(3))["board"]["project"] == "earlier"
    create(tmp_path / "state", "current", sid(2))
    result = view.workers(sid(3))
    assert result["board"]["project"] == "current" and "other_projects" not in result


def test_view_says_when_time_ran_out(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "demo", sid(1))
    transcript(config, 1, continued(1, sid(2)))
    monkeypatch.setattr(view, "MOVE_SECONDS", 0)
    assert view.workers(sid(2)) == {"board": None, "undecided": True}
    assert view.workers(sid(1))["board"]["project"] == "demo"  # Its owner needs no lookup.
    assert sessions.moved(sid(1), sid(2))  # The limit ends with the view.


def test_time_limit_covers_all_owners_together(config, tmp_path, monkeypatch):
    """One long transcript cannot add its own limit to the next one's."""
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    clock = iter(range(1000))
    monkeypatch.setattr(sessions.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(sessions, "BLOCK", 10)
    for number in range(1, 6):
        create(tmp_path / "state", f"p{number}", sid(number))
        transcript(config, number, b"x" * 25)
    assert view.workers(sid(9)) == {"board": None, "undecided": True}
    assert next(clock) <= view.MOVE_SECONDS + 1 + 2 * 5 + 1  # Then only looks at the clock, and no reading.


def test_view_is_not_sure_about_a_transcript_over_the_limit(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    monkeypatch.setattr(sessions, "BLOCK", 100)
    monkeypatch.setattr(sessions, "TRANSCRIPT_LIMIT", 1000)
    create(tmp_path / "state", "demo", sid(1))
    transcript(config, 1, continued(1, sid(2)), b"x" * 2000)
    assert view.workers(sid(2)) == {"board": None, "undecided": True}


def test_transcript_over_the_limit_hides_no_known_move(config, tmp_path, monkeypatch):
    """Neither its own nor that of another owner, whose board changed last and is looked up first."""
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    monkeypatch.setattr(sessions, "BLOCK", 100)
    monkeypatch.setattr(sessions, "TRANSCRIPT_LIMIT", 1000)
    os.utime(create(tmp_path / "state", "demo", sid(1)), (1, 1))
    create(tmp_path / "state", "other", sid(7))
    transcript(config, 7, b"x" * 2000)
    transcript(config, 1, b"x" * 2000, continued(1, sid(2)))
    moved(config, 3, sid(1))
    for number in (2, 3):
        result = view.workers(sid(number))
        assert result["board"]["project"] == "demo" and "undecided" not in result


@pytest.mark.parametrize("last", ["earlier", "current"])
def test_view_prefers_the_latest_owner_whichever_board_changed_last(config, tmp_path, monkeypatch, last):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    paths = {"earlier": create(tmp_path / "state", "earlier", sid(1)), "current": create(tmp_path / "state", "current", sid(2))}
    for project, path in paths.items():
        os.utime(path, (2, 2) if project == last else (1, 1))
    transcript(config, 1, continued(1, sid(2)))
    transcript(config, 2, continued(2, sid(3)))
    assert view.workers(sid(3))["board"]["project"] == "current"


def test_no_board_is_shown_when_time_ran_out_before_a_later_owner(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    os.utime(create(tmp_path / "state", "current", sid(2)), (1, 1))
    create(tmp_path / "state", "earlier", sid(1))
    now = [0]
    monkeypatch.setattr(sessions.time, "monotonic", lambda: now[0])

    def lookup(old, new):
        if sessions.expired():
            return False
        now[0] += view.MOVE_SECONDS  # The first owner takes all the time.
        return True

    monkeypatch.setattr(sessions, "moved", lookup)
    assert view.workers(sid(3)) == {"board": None, "undecided": True}


def test_view_is_not_sure_after_too_many_moves(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    monkeypatch.setattr(sessions, "MOVE_LIMIT", 3)
    create(tmp_path / "state", "demo", sid(1))
    transcript(config, 1, *(continued(1, sid(number)) for number in range(2, 6)))
    transcript(config, 5, continued(5, sid(6)))
    assert view.workers(sid(5))["board"]["project"] == "demo"
    assert view.workers(sid(9)) == {"board": None, "undecided": True}


def test_only_owner_found_in_time_is_shown_without_reading_again(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "demo", sid(1))
    now = [0]
    monkeypatch.setattr(sessions.time, "monotonic", lambda: now[0])

    def lookup(old, new):
        now[0] += view.MOVE_SECONDS
        return True

    monkeypatch.setattr(sessions, "moved", lookup)
    assert view.workers(sid(2))["board"]["project"] == "demo"


def test_board_taken_over_during_the_lookup_is_found(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    path = create(tmp_path / "state", "demo", sid(1))

    def lookup(old, new):
        with closing(sqlite3.connect(path)) as db:
            db.execute("UPDATE owner SET session=?", (new,))
            db.commit()
        return True

    monkeypatch.setattr(sessions, "moved", lookup)
    assert view.workers(sid(2))["board"]["project"] == "demo"


def test_job_records_need_no_transcript(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    monkeypatch.setattr(sessions, "records", lambda path: pytest.fail(f"read {path}"))
    create(tmp_path / "state", "demo", sid(1))
    moved(config, 2, sid(1))
    assert view.workers(sid(2))["board"]["project"] == "demo"


def test_board_that_was_locked_at_first_stays_named(config, tmp_path, monkeypatch):
    """It can belong to a later owner than the one that was found."""
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "earlier", sid(1))
    transcript(config, 1, continued(1, sid(2)))
    scans, find = [["later"], []], view.find
    monkeypatch.setattr(view, "find", lambda ids, resolved: (
        (found := find(ids, resolved))[0], scans.pop(0), found[2]))
    result = view.workers(sid(2))
    assert result["board"]["project"] == "earlier" and result["unreadable"] == ["later"]


def test_board_that_could_be_read_again_is_not_named_unreadable(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "earlier", sid(1))
    create(tmp_path / "state", "current", sid(2))
    transcript(config, 1, continued(1, sid(2)))
    first, find = [True], view.find

    def lookup(ids, resolved):
        if first.pop() if first else False:
            return [], ["current"], [sid(1), sid(2)]
        return find(ids, resolved)

    monkeypatch.setattr(view, "find", lookup)
    transcript(config, 2, continued(2, sid(3)))
    result = view.workers(sid(3))
    assert result["board"]["project"] == "current" and "unreadable" not in result


def test_view_is_not_sure_after_too_many_earlier_moves(config, tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    monkeypatch.setattr(sessions, "MOVE_LIMIT", 3)
    create(tmp_path / "state", "demo", sid(1))
    for number in range(2, 7):
        moved(config, number, sid(number - 1))
    assert view.workers(sid(4))["board"]["project"] == "demo"
    assert view.workers(sid(6)) == {"board": None, "undecided": True}


def test_time_limit_covers_job_records(config, monkeypatch):
    moved(config, 2, sid(1))
    with sessions.within(0) as limit:
        assert sessions.ancestors(sid(2)) == [] and limit.incomplete
    assert sessions.ancestors(sid(2)) == [sid(1)]


def test_only_the_view_has_a_time_limit(config, running, tmp_path, monkeypatch):
    """For init and locate a slow answer is better than none."""
    monkeypatch.setattr(board, "home", lambda: tmp_path / "private")
    monkeypatch.setattr(board, "legacy_home", lambda: tmp_path / "legacy-cache")
    monkeypatch.setattr(view, "MOVE_SECONDS", 0)
    limits, moves = [], sessions.next_ids
    monkeypatch.setattr(sessions, "next_ids", lambda session: limits.append(sessions.LIMIT.get()) or moves(session))
    running[:] = [(1, "lead")]

    def call(number, *args):
        return cli.execute(cli.parser().parse_args(["--root", str(tmp_path), "--owner", sid(number), *args]))

    call(1, "init", "claude")
    transcript(config, 1, continued(1, sid(2)))
    running[:] = [(2, "lead")]
    assert call(2, "locate", sid(1))["to"] == "lead"
    assert call(2, "init", "claude")["owner"]["session"] == sid(2)
    assert limits and not any(limits)


def test_view_finds_the_board_from_the_earlier_of_two_successors(config, tmp_path, monkeypatch):
    """The owner was moved, resumed, and moved again. The first moved session still continues its conversation."""
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    create(tmp_path / "state", "demo", sid(1))
    transcript(config, 1, continued(1, sid(2)), {"type": "user"}, continued(1, sid(3)))
    assert [view.workers(sid(number))["board"]["project"] for number in (2, 3)] == ["demo", "demo"]
    assert view.workers(sid(4)) == {"board": None}
