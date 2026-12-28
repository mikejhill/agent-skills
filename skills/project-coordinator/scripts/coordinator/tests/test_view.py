"""Show a coordinator's workers to a display without ever changing a board."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from coordinator import board, cli
from coordinator import view as view_module

BOARDS = sorted((Path(__file__).parent / "boards").glob("*.sql"))


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "state")
    return tmp_path / "state"


def create(state, project="demo", session="mine", workers=()):
    """A current board. Each worker is (name, status) or (name, status, column values)."""
    folder = state / project
    folder.mkdir(mode=0o700, parents=True)
    with closing(sqlite3.connect(folder / "board.sqlite3")) as db:
        db.row_factory = sqlite3.Row
        board.upgrade(db)
        db.execute("INSERT INTO owner VALUES(1,?,'claude')", (session,))
        for name, status, *extra in workers:
            values = {"name": name, "role": f"Role of {name}", "backend": "claude", "status": status,
                      "checkpoint": f"Note of {name}", "revision": 1, "updated": "2026-12-01 10:00:00",
                      **(extra[0] if extra else {})}
            db.execute(f"INSERT INTO workers({','.join(values)}) VALUES({','.join('?' * len(values))})",
                       tuple(values.values()))
        db.commit()
    return folder / "board.sqlite3"


def view(*args):
    return cli.execute(cli.parser().parse_args(["workers", *args]))


def names(result):
    return {group["key"]: [w["name"] for w in group["workers"]] for group in result["board"]["groups"]}


def days_ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


def test_no_state_folder_means_no_board(state):
    assert view("mine") == {"board": None}
    assert not state.exists()


def test_other_sessions_board_is_not_shown(state):
    create(state, session="other", workers=[("one", "Active")])
    assert view("mine") == {"board": None}


def test_every_status_lands_in_its_digest_group(state):
    create(state, workers=[(status.lower(), status) for status in (*board.STATUSES, "Reserved", "Resolved")])
    result = view("mine")
    assert names(result) == {"waiting_on_you": ["blocked", "lost"], "ready_for_review": ["review"],
                             "landing": ["landing"], "working": ["active", "reserved"], "idle": ["idle", "stopped"]}
    assert result["board"]["resolved"] == 1 and "resolved_workers" not in result["board"]


def test_worker_fields(state, tmp_path):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / ".git" / "HEAD").write_text("ref: refs/heads/demo/one\n", encoding="utf-8")
    path = create(state, workers=[("one", "Review", {
        "harness": "claude", "model": "opus", "pr": "https://github.com/o/r/pull/7", "address": "id-1",
        "updated": "2026-12-01 10:00:00", "workspace": str(repo)})])
    with closing(sqlite3.connect(path)) as db:
        db.executemany("INSERT INTO messages(worker,kind,body,status) VALUES('one',?,'x',?)",
                       [("steer", "Undelivered"), ("steer", "Unverified"), ("steer", "Sent"), ("stop", "Queued")])
        db.commit()
    assert view("mine")["board"]["groups"][1]["workers"] == [{
        "name": "one", "role": "Role of one", "status": "Review", "checkpoint": "Note of one",
        "updated": "2026-12-01 10:00:00", "harness": "claude", "backend": "claude", "model": "opus",
        "pr": "https://github.com/o/r/pull/7", "address": "id-1", "branch": "demo/one", "undelivered": 2,
        "workspace": str(repo), "revision": 1}]


def test_linked_worktree_branch(state, tmp_path):
    tree, git = tmp_path / "tree", tmp_path / "repo" / ".git" / "worktrees" / "tree"
    tree.mkdir()
    git.mkdir(parents=True)
    (tree / ".git").write_text(f"gitdir: {git.as_posix()}\n", encoding="utf-8")
    (git / "HEAD").write_text("ref: refs/heads/demo/two\n", encoding="utf-8")
    create(state, workers=[("two", "Active", {"workspace": str(tree)}),
                           ("gone", "Active", {"workspace": str(tmp_path / "removed")})])
    assert {w["name"]: w["branch"] for w in view("mine")["board"]["groups"][3]["workers"]} == {
        "two": "demo/two", "gone": None}


def test_no_branch_is_read_from_another_machine(state, tmp_path, monkeypatch):
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / ".git").write_text("gitdir: //server/share/repo/.git/worktrees/tree\n", encoding="utf-8")
    create(state, workers=[("linked", "Active", {"workspace": str(tree)}),
                           ("whole", "Active", {"workspace": "//server/share/repo"})])
    looked, read_text, is_file = [], Path.read_text, Path.is_file
    monkeypatch.setattr(Path, "read_text", lambda path, *a, **k: looked.append(path.as_posix()) or read_text(path, *a, **k))
    monkeypatch.setattr(Path, "is_file", lambda path, *a, **k: looked.append(path.as_posix()) or is_file(path, *a, **k))
    assert [w["branch"] for w in view("mine")["board"]["groups"][3]["workers"]] == [None, None]
    assert (tree / ".git").as_posix() in looked and not [path for path in looked if "server" in path]


def test_reopened_worker_shows_the_branch_it_is_on_now(state, tmp_path):
    git = tmp_path / "repo" / ".git"
    git.mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/demo/next\n", encoding="utf-8")
    loose = tmp_path / "loose" / ".git"
    loose.mkdir(parents=True)
    (loose / "HEAD").write_text("0123456789abcdef0123456789abcdef01234567\n", encoding="utf-8")
    create(state, workers=[("back", "Active", {"branch": "demo/first", "workspace": str(git.parent)}),
                           ("gone", "Active", {"branch": "demo/kept", "workspace": str(tmp_path / "removed")}),
                           ("loose", "Active", {"branch": "demo/first", "workspace": str(loose.parent)})])
    assert {w["name"]: w["branch"] for w in view("mine")["board"]["groups"][3]["workers"]} == {
        "back": "demo/next", "gone": "demo/kept", "loose": None}


def test_display_gets_the_stale_limit(state):
    create(state)
    assert view("mine")["board"]["stale_days"] == board.STALE_DAYS


def test_owner_and_workers_come_from_one_snapshot(state, monkeypatch):
    path = create(state, workers=[("before", "Active")])
    read = view_module.read

    def replaced(db, *args):
        with pytest.raises(sqlite3.OperationalError):
            take_over(path)
        return read(db, *args)

    monkeypatch.setattr(view_module, "read", replaced)
    assert names(view("mine"))["working"] == ["before"]


def test_coordinator_can_write_while_workspaces_are_read(state, monkeypatch):
    path = create(state, workers=[("one", "Active")])
    monkeypatch.setattr(view_module, "branch", lambda workspace: take_over(path))
    assert names(view("mine"))["working"] == ["one"]
    assert view("mine") == {"board": None}


def take_over(path):
    with closing(sqlite3.connect(path, timeout=0)) as other:
        other.execute("UPDATE owner SET session='other'")
        other.commit()


def test_resolved_workers_on_request(state):
    create(state, workers=[("done", "Resolved", {"branch": "demo/done"}), ("open", "Active")])
    listed = view("mine", "--resolved")["board"]
    assert [(w["name"], w["branch"]) for w in listed["resolved_workers"]] == [("done", "demo/done")]


def test_long_text_is_shortened(state):
    create(state, workers=[("one", "Active", {"checkpoint": "x" * 50_000})])
    text = view("mine")["board"]["groups"][3]["workers"][0]["checkpoint"]
    assert len(text) < 21_000 and text.endswith("[Shortened]")


def test_many_long_texts_fit_one_answer(state):
    text = {"role": "\U0001f600" * 15_000, "checkpoint": "\u65e5" * 15_000}
    create(state, workers=[(f"w{index}", "Resolved", text) for index in range(60)])
    result = view("mine", "--resolved")
    assert len(result["board"]["resolved_workers"]) == 50
    assert len(json.dumps(result, ensure_ascii=True)) < 4 * 1024 * 1024


def test_latest_of_several_projects_by_any_change(state):
    boards = [create(state, project, workers=[(project, "Idle")]) for project in ("first", "second")]
    for order in ((0, 1), (1, 0)):
        for age, index in enumerate(order):
            os.utime(boards[index], (1_800_000_000 - age * 60, 1_800_000_000 - age * 60))
        result = view("mine")
        assert [result["board"]["project"], *result["other_projects"]] == [("first", "second")[index] for index in order]


def test_log_that_vanishes_does_not_hide_its_board(state, monkeypatch):
    path = create(state, workers=[("one", "Active")])
    path.with_name("board.sqlite3-wal").touch()
    look = Path.stat

    def removed_first(target, **options):
        if target.name.endswith("-wal"):
            target.unlink(missing_ok=True)
        return look(target, **options)

    monkeypatch.setattr(Path, "stat", removed_first)
    assert view_module.written(path) == look(path).st_mtime_ns
    assert names(view("mine"))["working"] == ["one"]


def test_empty_log_does_not_make_a_board_the_latest(state):
    older, newer = [create(state, project, workers=[(project, "Idle")]) for project in ("older", "newer")]
    os.utime(older, (1_700_000_000, 1_700_000_000))
    os.utime(newer, (1_800_000_000, 1_800_000_000))
    older.with_name("board.sqlite3-wal").touch()
    assert view_module.written(older) == 1_700_000_000 * 10**9
    assert view("mine")["board"]["project"] == "newer"


def test_resolved_workers_are_only_counted_until_asked_for(state):
    create(state, workers=[("open", "Active"), *((f"done-{index}", "Resolved") for index in range(60))])
    rows, hidden, count, _ = read_rows(state / "demo" / "board.sqlite3", False)
    assert ([row["name"] for row in rows], hidden, count) == (["open"], [], 60)
    assert len(view("mine", "--resolved")["board"]["resolved_workers"]) == 50


def read_rows(path, resolved):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return view_module.read(db, resolved)


def test_locked_board_is_named(state):
    path = create(state, workers=[("one", "Active")])
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.execute("BEGIN EXCLUSIVE")
        assert view("mine") == {"board": None, "unreadable": ["demo"]}
    assert view("mine")["board"]["project"] == "demo"


def test_missing_or_broken_board_does_not_hide_another(state):
    create(state, workers=[("one", "Active")])
    (state / "empty").mkdir()
    (state / "broken").mkdir(mode=0o700)
    (state / "broken" / "board.sqlite3").write_text("not a database" * 100, encoding="utf-8")
    result = view("mine")
    assert result["board"]["project"] == "demo" and result["unreadable"] == ["broken"]


@pytest.mark.skipif(os.name == "nt", reason="Windows has no such modes")
def test_board_others_can_reach_is_refused(state):
    create(state, workers=[("one", "Active")])
    create(state, "shared", workers=[("two", "Active")]).parent.chmod(0o755)
    assert view("mine")["board"]["project"] == "demo" and "other_projects" not in view("mine")


def test_closed_project_folder_is_named(state, monkeypatch):
    create(state, workers=[("one", "Active")])
    closed, lstat = create(state, "closed"), Path.lstat
    (state / "stray.txt").touch()

    def refused(path):
        if path == closed:
            raise PermissionError(13, "Permission denied")
        return lstat(path)

    monkeypatch.setattr(Path, "lstat", refused)
    result = view("mine")
    assert result["board"]["project"] == "demo" and result["unreadable"] == ["closed"]


@pytest.mark.parametrize("dump", BOARDS, ids=lambda path: path.stem)
def test_reads_every_released_schema_unchanged(state, dump):
    folder = state / "older"
    folder.mkdir(mode=0o700, parents=True)
    path = folder / "board.sqlite3"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(dump.read_text(encoding="utf-8"))
        owner = db.execute("SELECT session FROM owner").fetchone()[0]
    before = path.read_bytes()
    result = view(owner, "--resolved")
    shown = [w["name"] for group in result["board"]["groups"] for w in group["workers"]]
    assert {"dates", "parser"} <= {*shown, *(w["name"] for w in result["board"]["resolved_workers"])}
    assert path.read_bytes() == before and [p.name for p in folder.iterdir()] == ["board.sqlite3"]
