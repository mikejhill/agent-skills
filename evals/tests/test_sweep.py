import json
import os
import subprocess
import sys
import time

from evalkit import workspace

LOGIN = {"claudeAiOauth": {"accessToken": "a", "refreshToken": "r", "expiresAt": 1}}


def _dead_pid():
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


def _run_folder(root, name, pid=None, keep=False, logins=(".credentials.json", ".credentials.json.orig")):
    path = root / name
    (path / "claude-config").mkdir(parents=True)
    (path / "work").mkdir()
    if pid is not None:
        (path / workspace.OWNER_FILE).write_text(json.dumps({"pid": pid, "keep": keep}), encoding="utf-8")
    for login in logins:
        (path / "claude-config" / login).write_text(json.dumps(LOGIN), encoding="utf-8")
    return path


def _age(path):
    old = time.time() - workspace.UNOWNED_GRACE_SECONDS - 60
    os.utime(path, (old, old))


def test_new_run_dir_records_owner_and_keep(private_work_root):
    path = workspace.new_run_dir("run", keep=True)
    assert json.loads((path / workspace.OWNER_FILE).read_text()) == {"pid": os.getpid(), "keep": True}
    assert path.parent == private_work_root


def test_sweep_removes_only_abandoned_runs(tmp_path):
    dead = _dead_pid()
    gone = _run_folder(tmp_path, "run-0000000a", dead)
    mine = _run_folder(tmp_path, "run-0000000b", os.getpid())
    kept = _run_folder(tmp_path, "run-0000000c", dead, keep=True,
                       logins=(".credentials.json", ".credentials.json.orig", ".credentials.json.evals-1a2b"))
    (kept / "work" / "auth.json").write_text("fixture", encoding="utf-8")
    (kept / "trace.jsonl").write_text("x", encoding="utf-8")
    (tmp_path / "empty.gitconfig").write_text("", encoding="utf-8")
    swept = workspace.sweep_abandoned_runs(tmp_path)
    assert (swept["folders"], swept["logins"], swept["failed"]) == (1, 5, [])
    assert not gone.exists()
    assert (mine / "claude-config" / ".credentials.json").exists()
    assert not list((kept / "claude-config").iterdir())
    assert (kept / "trace.jsonl").exists() and (kept / "work" / "auth.json").exists()
    assert (tmp_path / "empty.gitconfig").exists()


def test_other_folders_are_never_touched(tmp_path):
    notes = _run_folder(tmp_path, "my-notes", None)
    _age(notes)
    assert workspace.sweep_abandoned_runs(tmp_path)["logins"] == 0
    assert (notes / "claude-config" / ".credentials.json").exists()


def test_unowned_run_folders_lose_only_logins_after_a_day(tmp_path):
    fresh = _run_folder(tmp_path, "run-0000000d", None)
    stale = _run_folder(tmp_path, "run-0000000e", None)
    (stale / "trace.jsonl").write_text("x", encoding="utf-8")
    _age(stale)
    swept = workspace.sweep_abandoned_runs(tmp_path)
    assert (swept["folders"], swept["logins"]) == (0, 2)
    assert (fresh / "claude-config" / ".credentials.json").exists()
    assert (stale / "trace.jsonl").exists() and not list((stale / "claude-config").iterdir())


def test_unreadable_owner_is_left_alone(tmp_path):
    path = _run_folder(tmp_path, "run-0000000f", None)
    (path / workspace.OWNER_FILE).write_text("not json", encoding="utf-8")
    _age(path)
    assert workspace.sweep_abandoned_runs(tmp_path)["logins"] == 0
    assert (path / "claude-config" / ".credentials.json").exists()


def test_links_are_not_followed(tmp_path):
    outside = tmp_path / "outside"
    (outside / "real").mkdir(parents=True)
    (outside / "real" / ".credentials.json").write_text("{}", encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    kept = _run_folder(root, "run-00000010", _dead_pid(), keep=True, logins=())
    (kept / "claude-config").rmdir()
    gone = _run_folder(root, "run-00000011", _dead_pid(), logins=())
    (gone / "claude-config").rmdir()
    try:
        (kept / "claude-config").symlink_to(outside / "real", target_is_directory=True)
        (gone / "claude-config").symlink_to(outside / "real", target_is_directory=True)
        (root / "run-00000012").symlink_to(outside, target_is_directory=True)
    except OSError:
        return  # no symlink rights (Windows without developer mode)
    workspace.sweep_abandoned_runs(root)
    assert (outside / "real" / ".credentials.json").exists()
    assert not gone.exists()


def test_unsynced_refresh_is_saved_before_deletion(tmp_path):
    real = tmp_path / "real.json"
    real.write_text(json.dumps(LOGIN), encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    run = _run_folder(root, "run-00000013", _dead_pid())
    refreshed = {"claudeAiOauth": {"accessToken": "a2", "refreshToken": "r2", "expiresAt": 2}}
    (run / "claude-config" / ".credentials.json").write_text(json.dumps(refreshed), encoding="utf-8")
    swept = workspace.sweep_abandoned_runs(root, reals={"claude-config/.credentials.json": real})
    assert swept["refreshes_saved"] == 1 and not run.exists()
    assert json.loads(real.read_text()) == refreshed


def test_a_failure_does_not_stop_the_sweep(tmp_path, monkeypatch):
    dead = _dead_pid()
    first = _run_folder(tmp_path, "run-00000014", dead)
    second = _run_folder(tmp_path, "run-00000015", dead)
    locked = first / "claude-config" / ".credentials.json"
    real_unlink = type(locked).unlink

    def unlink(self, missing_ok=False):
        if self == locked:
            raise PermissionError("in use")
        return real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(type(locked), "unlink", unlink)
    swept = workspace.sweep_abandoned_runs(tmp_path)
    assert swept["failed"] == [str(locked)]
    assert not second.exists()
    # The folder and its owner record stay, so the next start retries it as abandoned.
    assert (first / workspace.OWNER_FILE).exists() and locked.exists()


def test_live_process_is_alive():
    assert workspace._pid_alive(os.getpid())
    assert not workspace._pid_alive(_dead_pid())
