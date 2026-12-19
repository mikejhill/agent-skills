import json
import os
import subprocess
import sys
import time

from evalkit import workspace


def _dead_pid():
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


def _run_folder(root, name, pid, logins=(".credentials.json", ".credentials.json.orig")):
    path = root / name
    (path / "claude-config").mkdir(parents=True)
    (path / workspace.OWNER_FILE).write_text(json.dumps({"pid": pid}), encoding="utf-8")
    for login in logins:
        (path / "claude-config" / login).write_text("{}", encoding="utf-8")
    return path


def test_new_run_dir_records_its_owner(tmp_path, monkeypatch):
    monkeypatch.setenv("EVALS_WORK_ROOT", str(tmp_path))
    path = workspace.new_run_dir("run")
    assert json.loads((path / workspace.OWNER_FILE).read_text())["pid"] == os.getpid()


def test_sweep_removes_only_abandoned_runs(tmp_path):
    dead = _dead_pid()
    gone = _run_folder(tmp_path, "run-gone", dead)
    mine = _run_folder(tmp_path, "run-mine", os.getpid())
    kept = _run_folder(tmp_path, "run-kept", dead, logins=("auth.json", "auth.json.orig", "auth.json.evals-1a2b"))
    (kept / workspace.KEPT_FILE).touch()
    (kept / "trace.jsonl").write_text("x", encoding="utf-8")
    (tmp_path / "empty.gitconfig").write_text("", encoding="utf-8")
    assert workspace.sweep_abandoned_runs(tmp_path) == {"folders": 1, "logins": 5}
    assert not gone.exists()
    assert (mine / "claude-config" / ".credentials.json").exists()
    assert (kept / "trace.jsonl").exists() and not list((kept / "claude-config").iterdir())
    assert (tmp_path / "empty.gitconfig").exists()


def test_unowned_folders_wait_a_day(tmp_path):
    fresh = tmp_path / "old-runner-fresh"
    stale = tmp_path / "old-runner-stale"
    for path in (fresh, stale):
        path.mkdir()
        (path / "auth.json").write_text("{}", encoding="utf-8")
    old = time.time() - workspace.UNOWNED_GRACE_SECONDS - 60
    os.utime(stale, (old, old))
    assert workspace.sweep_abandoned_runs(tmp_path) == {"folders": 1, "logins": 1}
    assert fresh.exists() and not stale.exists()


def test_unreadable_owner_is_left_alone(tmp_path):
    path = tmp_path / "run-x"
    path.mkdir()
    (path / workspace.OWNER_FILE).write_text("not json", encoding="utf-8")
    assert workspace.sweep_abandoned_runs(tmp_path) == {"folders": 0, "logins": 0}
    assert path.exists()


def test_symlinked_folder_is_not_followed(tmp_path):
    target = _run_folder(tmp_path / "elsewhere", "run-target", _dead_pid())
    root = tmp_path / "root"
    root.mkdir()
    try:
        (root / "run-link").symlink_to(target, target_is_directory=True)
    except OSError:
        return
    assert workspace.sweep_abandoned_runs(root) == {"folders": 0, "logins": 0}
    assert (target / "claude-config" / ".credentials.json").exists()


def test_live_process_is_alive():
    assert workspace._pid_alive(os.getpid())
    assert not workspace._pid_alive(_dead_pid())
