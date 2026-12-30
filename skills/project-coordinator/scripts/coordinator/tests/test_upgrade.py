"""Upgrade boards that earlier versions wrote, and make running coordinators notice a changed skill.

boards/ holds one dump per board schema ever released, oldest first, named by its number. Never edit one:
real projects still have them.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import threading

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from coordinator import board, cli, skill

BOARDS = sorted((Path(__file__).parent / "boards").glob("*.sql"))
FIRST = BOARDS[0]


@pytest.fixture
def call(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    monkeypatch.setattr(board, "legacy_home", lambda: tmp_path / "cache")

    def invoke(*args, owner="primary", project="moved"):
        argv = ["--root", str(tmp_path), "--owner", owner, "--project", project, *args]
        return cli.execute(cli.parser().parse_args(argv))

    return invoke


def restore(dump, tmp_path, digest="d" * 20):
    # The first version kept boards in the cache, keyed by slug and folder.
    folder = tmp_path / "cache" / f"moved-{digest}" if dump == FIRST else tmp_path / "state" / "moved"
    folder.mkdir(parents=True, mode=0o700)
    with closing(sqlite3.connect(folder / "board.sqlite3")) as db:
        db.executescript(dump.read_text(encoding="utf-8"))
    (folder / "MEMORY.md").write_text("Old decisions", encoding="utf-8")
    return folder


def rows(folder, table):
    with closing(sqlite3.connect(folder / "board.sqlite3")) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(f"SELECT * FROM {table} ORDER BY 1")]


def shape(db):
    tables = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    return {name: ({row[1:] for row in db.execute(f"PRAGMA table_info({name})")},
                   {(index[1:], *db.execute(f"PRAGMA index_info({index[1]})"))
                    for index in db.execute(f"PRAGMA index_list({name})")}) for name in tables}


@pytest.mark.parametrize("dump", BOARDS, ids=lambda path: path.stem)
def test_running_coordinator_upgrades_itself(call, tmp_path, dump):
    folder = restore(dump, tmp_path)
    before = {table: rows(folder, table) for table in ("workers", "messages", "owner")}
    with pytest.raises(ValueError, match="skill changed") as refused:
        call("reserve", "extra", "codex", "Other task", "Pending")
    assert str(skill.SKILL) in str(refused.value) and "did not run" in str(refused.value)

    state = call("init", "codex")
    assert "skill_changed" in state
    assert {worker["name"] for worker in state["workers"]} == {"dates", "parser"}
    folder = Path(state["directory"])
    assert folder == tmp_path / "state" / "moved"
    assert (folder / "MEMORY.md").read_text(encoding="utf-8") == "Old decisions"
    assert (folder / "INSTRUCTIONS.md").is_file()
    for table, old in before.items():
        new = rows(folder, table)
        assert len(new) == len(old)
        for left, right in zip(old, new, strict=True):
            assert left.items() <= right.items()

    revision = next(worker["revision"] for worker in state["workers"] if worker["name"] == "dates")
    assert call("record", "dates", str(revision), "Active", "Follow-up")["address"] == "id-1"
    assert call("reserve", "extra", "codex", "Other task", "Pending")["status"] == "Reserved"
    assert "skill_changed" not in call("status")


def test_commands_can_upgrade_a_board_at_the_same_time(tmp_path):
    def upgrade(path, start):
        db = sqlite3.connect(path, timeout=20, isolation_level="IMMEDIATE")
        db.row_factory = sqlite3.Row
        start.wait()
        board.upgrade(db)
        db.close()

    for attempt in range(10):
        path = tmp_path / f"{attempt}.sqlite3"
        with closing(sqlite3.connect(path)) as db:
            db.executescript(BOARDS[-2].read_text(encoding="utf-8"))
        start = threading.Barrier(6)
        with ThreadPoolExecutor(6) as pool:
            for done in [pool.submit(upgrade, path, start) for _ in range(6)]:
                done.result()


def test_every_board_schema_has_a_dump(call, tmp_path):
    call("init", "codex")
    with closing(sqlite3.connect(tmp_path / "state" / "moved" / "board.sqlite3")) as db:
        current = shape(db)
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(BOARDS[-1].read_text(encoding="utf-8"))
        newest = shape(db)
    assert newest == current, "The board schema changed. Keep every dump in tests/boards and add one for the new schema."


def test_changed_skill_is_noticed(call, monkeypatch):
    assert "skill_changed" not in call("init", "codex")
    call("reserve", "dates", "managed", "Fix dates", "Pending")
    monkeypatch.setattr(skill, "fingerprint", lambda: "newer")
    assert "skill_changed" in call("status")
    # Someone else reading the board has nothing to upgrade.
    assert "skill_changed" not in call("status", owner="other")
    with pytest.raises(ValueError, match="mismatch"):
        call("prs", owner="other")
    with pytest.raises(ValueError, match="did not run"):
        call("prs")
    # A new session has just read the skill.
    assert "skill_changed" not in call("init", "codex", "--replace", "primary", owner="other")
    assert call("prs", owner="other") == {"pulls": []}


def test_update_during_init_is_noticed_next(call, monkeypatch):
    call("init", "codex")
    reads = iter(["newer", "newest"])
    monkeypatch.setattr(skill, "fingerprint", lambda: next(reads))
    assert "skill_changed" in call("init", "codex")
    with pytest.raises(ValueError, match="did not run"):
        call("prs")


def test_running_turn_blocks_neither_stop_nor_init(call, tmp_path, monkeypatch):
    call("init", "codex")
    call("reserve", "dates", "managed", "Fix dates", "Pending")
    with closing(sqlite3.connect(tmp_path / "state" / "moved" / "board.sqlite3")) as db, db:
        db.execute("UPDATE workers SET run='turn', status='Active'")
    monkeypatch.setattr(skill, "fingerprint", lambda: "newer")
    stopped = call("stop", "dates")
    assert stopped["delivery"] == "Queued" and "skill_changed" in stopped
    assert call("init", "codex")["workers"][0]["status"] == "Active"


def test_old_board_waits_for_its_running_turn(call, tmp_path):
    folder = restore(FIRST, tmp_path)
    with closing(sqlite3.connect(folder / "board.sqlite3")) as db, db:
        db.execute("UPDATE workers SET run='turn' WHERE name='parser'")
    with pytest.raises(ValueError, match="Wait for its run command"):
        call("init", "codex")
    assert folder.is_dir()
    invoke = cli.parser().parse_args(["--legacy-board", str(folder), "--owner", "primary", "--project", "moved",
                                      "stop", "parser"])
    assert cli.execute(invoke)["delivery"] == "Queued"


def test_unreadable_skill_refuses_work_but_not_status_or_stop(call, tmp_path, monkeypatch):
    call("init", "codex")
    call("reserve", "dates", "managed", "Fix dates", "Pending")
    with closing(sqlite3.connect(tmp_path / "state" / "moved" / "board.sqlite3")) as db, db:
        db.execute("UPDATE workers SET run='turn', status='Active'")
    monkeypatch.setattr(skill, "SKILL", tmp_path / "absent" / "SKILL.md")
    for args in (("prs",), ("init", "codex")):
        with pytest.raises(ValueError, match="Cannot read"):
            call(*args)
    assert "skill_unreadable" in call("status")
    assert call("stop", "dates")["delivery"] == "Queued"


def test_own_board_is_adopted_among_several(call, tmp_path):
    mine, other = restore(FIRST, tmp_path), restore(FIRST, tmp_path, "e" * 20)
    with pytest.raises(ValueError, match="Several legacy boards"):
        call("init", "codex")
    with closing(sqlite3.connect(other / "board.sqlite3")) as db, db:
        db.execute("UPDATE owner SET session='someone-else'")
    third = restore(FIRST, tmp_path, "f" * 20)
    (third / "board.sqlite3").write_bytes(b"not a database" * 100)
    with pytest.raises(ValueError, match="Several legacy boards"):
        call("init", "codex")
    (third / "board.sqlite3").unlink()
    assert call("init", "codex")["legacy_boards"] == [str(other), str(third)]
    assert not mine.exists()


def test_second_coordinator_keeps_its_board_under_a_new_slug(call, tmp_path):
    restore(FIRST, tmp_path)
    other = restore(FIRST, tmp_path, "e" * 20)
    with closing(sqlite3.connect(other / "board.sqlite3")) as db, db:
        db.execute("UPDATE owner SET session='second'")
    call("init", "codex")
    for args in (("prs",), ("init", "codex")):
        with pytest.raises(ValueError, match="own board is still at") as refused:
            call(*args, owner="second")
        assert str(other) in str(refused.value)
    with pytest.raises(ValueError, match="not one of this slug's"):
        call("init", "codex", "--legacy", str(other), owner="third", project="renamed")
    state = call("init", "codex", "--legacy", str(other), owner="second", project="renamed")
    assert len(state["workers"]) == 2 and not other.exists()
    assert call("prs", owner="second", project="renamed")["pulls"] is not None
    assert len(call("status")["workers"]) == 2


def test_fingerprint_covers_instructions_only(tmp_path, monkeypatch):
    (tmp_path / "references").mkdir()
    main, reference = tmp_path / "SKILL.md", tmp_path / "references" / "recovery.md"
    main.write_bytes(b"One [a](references/recovery.md#x)\nTwo\n")
    reference.write_bytes(b"Recover\n")
    monkeypatch.setattr(skill, "SKILL", main)
    first = skill.fingerprint()
    (tmp_path / "README.md").write_text("For people", encoding="utf-8")
    main.write_bytes(b"One [a](references/recovery.md#x)\r\nTwo\r\n")
    assert skill.fingerprint() == first
    reference.write_bytes(b"Recover first\n")
    assert skill.fingerprint() != first
    for broken in (b"", b"\xff\xfe"):
        reference.write_bytes(broken)
        with pytest.raises(ValueError, match="Cannot read"):
            skill.fingerprint()
    for path in (reference, main):  # An unfinished update must never count as the new version.
        path.unlink()
        with pytest.raises(ValueError, match="Cannot read"):
            skill.fingerprint()


def test_shipped_helper_finds_its_skill():
    assert skill.SKILL.is_file() and skill.fingerprint()


def test_unknown_option_points_at_the_skill(capsys):
    with pytest.raises(SystemExit):
        cli.parser().parse_args(["reserve", "a", "codex", "R", "n", "--removed-option"])
    with pytest.raises(SystemExit):
        cli.parser().parse_args(["removed-command"])
    assert capsys.readouterr().err.count(str(skill.SKILL)) == 2


def test_retired_workers_become_resolved_and_can_reopen(call, tmp_path):
    folder = restore(BOARDS[1], tmp_path)
    with closing(sqlite3.connect(folder / "board.sqlite3")) as db, db:
        db.execute("UPDATE workers SET status='Retired', workspace=? WHERE name='dates'", (str(tmp_path),))
    assert [worker["name"] for worker in call("init", "codex")["workers"]] == ["parser"]
    assert [worker["name"] for worker in call("status", "--resolved")["workers"]] == ["dates"]
    assert call("reopen", "dates")["address"] == "id-1"
