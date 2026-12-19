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
    judge = _run_folder(tmp_path, "codex-judge-0000000a", dead)
    mine = _run_folder(tmp_path, "run-0000000b", os.getpid())
    kept = _run_folder(tmp_path, "run-0000000c", dead, keep=True,
                       logins=(".credentials.json", ".credentials.json.orig", ".credentials.json.evals-1a2b"))
    (kept / "work" / "auth.json").write_text("fixture", encoding="utf-8")
    (kept / "trace.jsonl").write_text("x", encoding="utf-8")
    (tmp_path / "empty.gitconfig").write_text("", encoding="utf-8")
    swept = workspace.sweep_abandoned_runs(tmp_path)
    assert (swept["folders"], swept["logins"], swept["failed"]) == (2, 7, [])
    assert not gone.exists() and not judge.exists()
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
    assert swept["failed"] == [] and not run.exists()
    assert json.loads(real.read_text()) == refreshed


def test_unsaved_refresh_keeps_the_folder(tmp_path, monkeypatch):
    real = tmp_path / "real.json"
    real.write_text(json.dumps(LOGIN), encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    run = _run_folder(root, "run-00000016", _dead_pid())
    refreshed = {"claudeAiOauth": {"accessToken": "a2", "refreshToken": "r2", "expiresAt": 2}}
    (run / "claude-config" / ".credentials.json").write_text(json.dumps(refreshed), encoding="utf-8")

    def locked(*_a, **_k):
        raise PermissionError("in use")

    original = workspace._write_private
    monkeypatch.setattr(workspace, "_write_private", locked)
    swept = workspace.sweep_abandoned_runs(root, reals={"claude-config/.credentials.json": real})
    assert "could not be saved" in swept["failed"][0]
    assert (run / "claude-config" / ".credentials.json").exists() and (run / workspace.OWNER_FILE).exists()
    monkeypatch.setattr(workspace, "_write_private", original)
    workspace.sweep_abandoned_runs(root, reals={"claude-config/.credentials.json": real})
    assert not run.exists() and json.loads(real.read_text()) == refreshed


def test_newer_real_login_supersedes_the_copy(tmp_path):
    real = tmp_path / "real.json"
    newer = {"claudeAiOauth": {"accessToken": "a9", "refreshToken": "r9", "expiresAt": 9}}
    real.write_text(json.dumps(newer), encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    run = _run_folder(root, "run-00000017", _dead_pid())
    refreshed = {"claudeAiOauth": {"accessToken": "a2", "refreshToken": "r2", "expiresAt": 2}}
    (run / "claude-config" / ".credentials.json").write_text(json.dumps(refreshed), encoding="utf-8")
    assert workspace.sweep_abandoned_runs(root, reals={"claude-config/.credentials.json": real})["failed"] == []
    assert not run.exists() and json.loads(real.read_text()) == newer


def test_linked_original_is_never_written_through(tmp_path):
    real = tmp_path / "real.json"
    real.write_text(json.dumps(LOGIN), encoding="utf-8")
    root = tmp_path / "root"
    root.mkdir()
    run = _run_folder(root, "run-00000018", _dead_pid(), logins=(".credentials.json",))
    (run / "claude-config" / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
        "accessToken": "x", "refreshToken": "y", "expiresAt": 3}}), encoding="utf-8")
    try:
        (run / "claude-config" / ".credentials.json.orig").symlink_to(real)
    except OSError:
        return
    workspace.sweep_abandoned_runs(root, reals={"claude-config/.credentials.json": real})
    assert json.loads(real.read_text()) == LOGIN


def test_only_runner_folder_names_are_swept(tmp_path):
    other = _run_folder(tmp_path, "backup-deadbeef", _dead_pid())
    assert workspace.sweep_abandoned_runs(tmp_path)["logins"] == 0 and other.exists()


def test_unreadable_folder_does_not_stop_the_sweep(tmp_path, monkeypatch):
    dead = _dead_pid()
    first = _run_folder(tmp_path, "run-00000019", dead)
    second = _run_folder(tmp_path, "run-0000001a", dead)
    real_iterdir = type(first).iterdir

    def iterdir(self):
        if self == first / "claude-config":
            raise PermissionError("denied")
        return real_iterdir(self)

    monkeypatch.setattr(type(first), "iterdir", iterdir)
    swept = workspace.sweep_abandoned_runs(tmp_path)
    assert swept["failed"] == [f"{first} (PermissionError)"] and not second.exists()


def test_owner_record_restored_when_folder_stays(tmp_path, monkeypatch):
    run = _run_folder(tmp_path, "run-0000001b", _dead_pid())
    real_rmdir = type(run).rmdir

    def rmdir(self):
        if self == run:
            raise PermissionError("in use")
        return real_rmdir(self)

    monkeypatch.setattr(type(run), "rmdir", rmdir)
    assert workspace.sweep_abandoned_runs(tmp_path)["failed"] == [str(run)]
    assert (run / workspace.OWNER_FILE).exists()


def test_read_only_login_copy_is_removed(tmp_path):
    import stat

    run = _run_folder(tmp_path, "run-0000001c", _dead_pid())
    os.chmod(run / "claude-config" / ".credentials.json", stat.S_IREAD)
    assert workspace.sweep_abandoned_runs(tmp_path)["failed"] == []
    assert not run.exists()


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


def test_missing_real_login_keeps_a_refreshed_copy(tmp_path):
    run = _run_folder(tmp_path, "run-0000001d", _dead_pid())
    refreshed = {"claudeAiOauth": {"accessToken": "a2", "refreshToken": "r2", "expiresAt": 2}}
    (run / "claude-config" / ".credentials.json").write_text(json.dumps(refreshed), encoding="utf-8")
    swept = workspace.sweep_abandoned_runs(tmp_path, reals={"claude-config/.credentials.json": tmp_path / "none"})
    assert "could not be saved" in swept["failed"][0] and run.exists()


def test_surviving_cli_keeps_the_folder(tmp_path):
    run = _run_folder(tmp_path, "run-0000001e", _dead_pid())
    cli = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        workspace.record_child(run, cli.pid)
        assert workspace.sweep_abandoned_runs(tmp_path)["logins"] == 0 and run.exists()
    finally:
        cli.kill()
        cli.wait()
    assert workspace.sweep_abandoned_runs(tmp_path)["folders"] == 1


def test_run_process_records_the_cli(private_work_root):
    path = workspace.new_run_dir("run")
    workspace.run_process([sys.executable, "-c", "pass"], cwd=path, env=dict(os.environ), stdin_text=None,
                          timeout=60, stdout_path=path / "out", stderr_path=path / "err")
    assert isinstance(json.loads((path / workspace.OWNER_FILE).read_text())["child"], int)


def test_linked_owner_record_is_unreadable(tmp_path):
    donor = _run_folder(tmp_path, "run-0000001f", _dead_pid())
    run = _run_folder(tmp_path, "run-00000020", None)
    try:
        (run / workspace.OWNER_FILE).symlink_to(donor / workspace.OWNER_FILE)
    except OSError:
        return
    workspace.sweep_abandoned_runs(tmp_path)
    assert (run / "claude-config" / ".credentials.json").exists()


def test_unreadable_subfolder_does_not_stop_the_sweep(tmp_path):
    if os.name == "nt":
        return
    first = _run_folder(tmp_path, "run-00000021", _dead_pid())
    locked = first / "work" / "locked"
    locked.mkdir()
    (locked / "f").write_text("x", encoding="utf-8")
    locked.chmod(0)
    second = _run_folder(tmp_path, "run-00000022", _dead_pid())
    try:
        workspace.sweep_abandoned_runs(tmp_path)
        assert not second.exists()
    finally:
        if locked.exists():
            locked.chmod(0o700)


def test_permission_fallback_never_follows_links(tmp_path):
    if os.name == "nt":
        return
    outside = tmp_path / "outside.txt"
    outside.write_text("x", encoding="utf-8")
    outside.chmod(0o444)
    run = _run_folder(tmp_path, "run-00000023", _dead_pid(), logins=())
    (run / "link").symlink_to(outside)
    run.chmod(0o500)
    try:
        workspace.sweep_abandoned_runs(tmp_path)
    finally:
        if run.exists():
            run.chmod(0o700)
    assert (outside.stat().st_mode & 0o777) == 0o444
