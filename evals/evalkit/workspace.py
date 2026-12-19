"""Per-run temp directories, process execution, and file snapshots."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

IS_WIN = os.name == "nt"
SKIP_DIRS = {".git", ".agents", ".claude", ".codex"}
# Variables that point git at another repository or index (set inside git hooks, for example).
GIT_SELECTORS = {
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_PREFIX", "GIT_CEILING_DIRECTORIES",
}


def temp_root() -> Path:
    """The runner's scratch area: EVALS_WORK_ROOT, else <OS temp>/agent-skills-evals.

    On Windows the default is ~/.cache/agent-skills-evals instead: Codex's Windows sandbox
    refuses writable roots under %TEMP%, and under %LOCALAPPDATA% when the caller runs in a
    packaged (MSIX) app whose writes there are redirected.
    """
    override = os.environ.get("EVALS_WORK_ROOT")
    if override:
        root = Path(override).expanduser().absolute()
    elif IS_WIN:
        root = Path.home() / ".cache" / "agent-skills-evals"
    else:
        # Per-user and private: traces come from authenticated sessions.
        root = Path(tempfile.gettempdir()) / f"agent-skills-evals-{os.getuid()}"
    if IS_WIN:
        root.mkdir(parents=True, exist_ok=True)
        return root
    root.parent.mkdir(parents=True, exist_ok=True)
    try:
        root.mkdir(mode=0o700)
    except FileExistsError:
        pass
    # Refuse rather than repair: chmod on a symlink or shared folder would change its target.
    st = os.lstat(root)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise PermissionError(f"{root} is not a plain directory; set EVALS_WORK_ROOT to a private folder")
    if st.st_uid != os.getuid():
        raise PermissionError(f"{root} is owned by another user")
    if st.st_mode & 0o077:
        raise PermissionError(f"{root} is readable by other users (chmod 700 it, or set EVALS_WORK_ROOT)")
    return root


def new_run_dir(label: str) -> Path:
    """A fresh run directory with inherited permissions.

    tempfile.mkdtemp creates 0o700 directories, which Python 3.13+ on Windows enforces with an
    owner-only ACL that Codex's sandbox token cannot open, so plain mkdir is used instead.
    """
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in label)[:60]
    root = temp_root()
    while True:
        path = root / f"{safe}-{secrets.token_hex(4)}"
        try:
            path.mkdir()
        except FileExistsError:
            continue
        # Who owns the folder, so a later sweep can tell a live run from one whose runner died.
        (path / OWNER_FILE).write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
        return path


OWNER_FILE = "owner.json"
KEPT_FILE = "kept"
# Login copies a run can hold: the lent file, its .orig twin, and a half-written refresh.
CREDENTIAL_NAMES = (".credentials.json", "auth.json")
UNOWNED_GRACE_SECONDS = 24 * 3600


def _pid_alive(pid: int) -> bool:
    """Whether a process with this id is running. Unsure counts as alive (never sweep a live run)."""
    if pid <= 0:
        return False
    if IS_WIN:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5  # access denied: it exists
        try:
            code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True  # exists, owned by someone else
    return True


def _abandoned(path: Path, now: float) -> bool:
    """A run folder whose runner is gone. Folders from runners that predate owner files count
    once they are a day old."""
    try:
        pid = int(json.loads((path / OWNER_FILE).read_text(encoding="utf-8"))["pid"])
    except FileNotFoundError:
        try:
            return now - path.stat().st_mtime > UNOWNED_GRACE_SECONDS
        except OSError:
            return False
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return pid != os.getpid() and not _pid_alive(pid)


def _login_copies(path: Path) -> list:
    return [f for f in path.rglob("*") if f.is_file() and f.name.split(".evals-")[0].removesuffix(".orig")
            in CREDENTIAL_NAMES]


def sweep_abandoned_runs(root: Path | None = None) -> dict:
    """Remove what killed runs left in the scratch root: a run deletes its login copies in a
    `finally` block, which a hard kill (closed terminal, sleep, reboot) skips.

    Folders kept with --keep lose only their login copies; other abandoned folders are removed.
    Folders of live runners, and anything that is not a plain folder, are left alone.
    """
    root = root or temp_root()
    swept = {"folders": 0, "logins": 0}
    now = time.time()
    for path in sorted(root.iterdir()):
        if path.is_symlink() or not path.is_dir() or not _abandoned(path, now):
            continue
        copies = _login_copies(path)
        if (path / KEPT_FILE).exists():
            for f in copies:
                f.unlink(missing_ok=True)
            swept["logins"] += len(copies)
            continue
        remove_tree(path)
        if not path.exists():
            swept["folders"] += 1
            swept["logins"] += len(copies)
    return swept


_CRED_LOCK = threading.Lock()
# Copies currently lent to running agents: copy path -> real path. Parallel runs share one login,
# so a refresh in one run is saved to the real file while the run is still going (see _sync_copy).
_ACTIVE_LENDS: dict = {}
_SYNC_SECONDS = 2.0
_sync_thread: threading.Thread | None = None


def lend_credential(real: Path, copy: Path) -> None:
    """Copy a login file into a run, keeping the original bytes to detect a token refresh."""
    global _sync_thread
    with _CRED_LOCK:
        data = real.read_bytes()
        copy.write_bytes(data)
        copy.with_name(copy.name + ".orig").write_bytes(data)
        _ACTIVE_LENDS[copy] = real
        if _sync_thread is None:
            _sync_thread = threading.Thread(target=_sync_loop, name="evals-credential-sync", daemon=True)
            _sync_thread.start()


def _write_private(target: Path, data: bytes, mode_from: Path) -> None:
    tmp = target.with_name(f"{target.name}.evals-{secrets.token_hex(4)}")
    try:
        # Owner-only from creation, then the reference file's own mode, so a refresh never widens access.
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        if not IS_WIN:
            os.chmod(tmp, stat.S_IMODE(mode_from.stat().st_mode))
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)  # a failed write or replace must not leave a login copy behind


def _complete_json(data: bytes) -> bool:
    """A login file the CLI has finished writing (both CLIs store JSON)."""
    try:
        json.loads(data.decode("utf-8"))
        return True
    except ValueError:
        return False


def _credentials(data: bytes) -> dict | None:
    """Map each field of the active login to whether it holds a value; None if not JSON.

    Only the CLI's own login is checked: Claude's `claudeAiOauth`, Codex's `tokens` and
    `OPENAI_API_KEY`. Other entries (such as MCP OAuth tokens) do not decide whether a refresh
    is saved. A logged-out CLI rewrites its login with empty tokens (Claude also with
    expiresAt 0). That is valid JSON, so it is rejected here rather than saved over the
    user's real login.
    """
    try:
        doc = json.loads(data.decode("utf-8"))
    except ValueError:
        return None
    if not isinstance(doc, dict):
        return {}
    found: dict = {}
    claude = doc.get("claudeAiOauth")
    if "claudeAiOauth" in doc:
        claude = claude if isinstance(claude, dict) else {}
        for key in ("accessToken", "refreshToken", "expiresAt"):
            found[f"claudeAiOauth/{key}"] = bool(claude.get(key))
    tokens = doc.get("tokens")
    if "tokens" in doc:
        tokens = tokens if isinstance(tokens, dict) else {}
        for key in ("access_token", "refresh_token"):
            found[f"tokens/{key}"] = bool(tokens.get(key))
    if "OPENAI_API_KEY" in doc:
        found["OPENAI_API_KEY"] = bool(doc.get("OPENAI_API_KEY"))
    return found


def _usable_refresh(now: bytes, then: bytes) -> bool:
    """A finished write that keeps every credential the lent login had filled in."""
    new, old = _credentials(now), _credentials(then) or {}
    if new is None:
        return False
    return all(new.get(key) for key, had in old.items() if had)


def _sync_copy(copy: Path, real: Path) -> None:
    """Save a refresh made in `copy` to the real login. Hold _CRED_LOCK.

    A refresh can rotate the refresh token, which would leave the real file with a spent one.
    The real file is written only while it still holds what was lent, so a newer login is never
    overwritten. Copies lent to other running agents are never touched while their CLI owns them:
    a run whose own refresh then fails with an auth error is retried with a fresh copy (run.py).
    """
    original = copy.with_name(copy.name + ".orig")
    if not (copy.is_file() and original.is_file()):
        return
    now, then = copy.read_bytes(), original.read_bytes()
    if now == then or not now.strip() or not _complete_json(now) or not _usable_refresh(now, then):
        return
    if not (real.is_file() and real.read_bytes() == then):
        return
    _write_private(real, now, real)
    original.write_bytes(now)


def sync_credentials() -> None:
    """Save any refresh the running copies hold to the real logins now."""
    with _CRED_LOCK:
        for copy, real in list(_ACTIVE_LENDS.items()):
            try:
                _sync_copy(copy, real)
            except OSError:
                continue  # retried on the next pass: the copy still differs from its .orig


def _sync_loop() -> None:
    while True:
        time.sleep(_SYNC_SECONDS)
        sync_credentials()


def release_credential(copy: Path, real: Path) -> None:
    """Delete a lent login file, first saving a token refresh back to the real one."""
    original = copy.with_name(copy.name + ".orig")
    with _CRED_LOCK:
        try:
            _sync_copy(copy, real)
        finally:
            _ACTIVE_LENDS.pop(copy, None)
            copy.unlink(missing_ok=True)
            original.unlink(missing_ok=True)


def kill_strays(path: Path) -> None:
    """End processes still running from inside a run folder (detached browsers, servers)."""
    needle = str(path)
    if IS_WIN:
        script = (
            "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and "
            "$_.CommandLine.IndexOf($env:EVALS_STRAY_DIR, [StringComparison]::OrdinalIgnoreCase) -ge 0 } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        exe = shutil.which("pwsh") or shutil.which("powershell")
        if exe:
            subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", script],
                           env=dict(os.environ, EVALS_STRAY_DIR=needle), capture_output=True, timeout=60)
    elif shutil.which("pkill"):
        subprocess.run(["pkill", "-9", "-f", "--", needle], capture_output=True, timeout=30)


def remove_tree(path: Path) -> None:
    def onerror(func, p, _exc):
        try:
            os.chmod(p, 0o700)
            func(p)
        except OSError:
            pass

    shutil.rmtree(path, onerror=onerror)


def snapshot(workdir: Path) -> set:
    out = set()
    for root, dirs, files in os.walk(workdir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            out.add(Path(root, f).relative_to(workdir).as_posix())
    return out


def git_env(base: dict | None = None, gitconfig: Path | None = None) -> dict:
    """Environment that hides the user's global and system git config (identity, aliases, hooks).

    Pass a per-run `gitconfig` path so a global setting written by one run cannot reach another.
    """
    empty = gitconfig or temp_root() / "empty.gitconfig"
    empty.write_text("", encoding="utf-8")  # truncate: an earlier writer cannot leave settings behind
    env = {k: v for k, v in (base if base is not None else os.environ).items() if k not in GIT_SELECTORS}
    return dict(
        env,
        GIT_CONFIG_GLOBAL=str(empty), GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="Eval Runner", GIT_AUTHOR_EMAIL="eval@example.invalid",
        GIT_COMMITTER_NAME="Eval Runner", GIT_COMMITTER_EMAIL="eval@example.invalid",
    )


def run_temp_env(run_dir: Path) -> dict:
    """TMPDIR, TEMP, and TMP pointing at a private folder in the disposable run directory.

    Anything the agent writes to the OS temp directory (a handoff file, a scratch clone) then
    stays out of the user's real temp folder and is removed with the run. On Windows the folder
    inherits the run directory's ACL (see new_run_dir: a 0o700 mkdir locks out Codex's sandbox);
    on POSIX it is 0o700.
    """
    tmp = run_dir / "tmp"
    if os.name == "nt":
        tmp.mkdir(parents=True, exist_ok=True)
    else:
        tmp.mkdir(mode=0o700, parents=True, exist_ok=True)
    return {"TMPDIR": str(tmp), "TEMP": str(tmp), "TMP": str(tmp)}


def run_git(workdir: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=workdir, env=git_env(), check=True, capture_output=True)


def prepare_workdir(case, workdir: Path) -> None:
    """Copy the case workspace, init git, run the scaffold script, commit nothing."""
    workdir.mkdir(parents=True, exist_ok=True)
    if case.workspace:
        shutil.copytree(case.workspace, workdir, dirs_exist_ok=True)
    if not (workdir / ".git").exists():
        run_git(workdir, "init", "-q", "-b", "main")
    if case.scaffold_script:
        env = dict(git_env(), EVAL_CASE_DIR=str(case.path))
        subprocess.run([sys.executable, str(case.scaffold_script)], cwd=workdir, env=env, check=True,
                       capture_output=True, timeout=120)


def _kill_tree(proc: subprocess.Popen) -> None:
    if IS_WIN:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass


def run_process(cmd: list, *, cwd: Path, env: dict, stdin_text: str | None, timeout: int,
                stdout_path: Path, stderr_path: Path) -> tuple[int | None, float, bool]:
    """Run cmd, streaming output to files. Returns (exit code, seconds, timed_out)."""
    start = time.monotonic()
    kwargs = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if IS_WIN else {"start_new_session": True}
    with open(stdout_path, "wb") as out, open(stderr_path, "wb") as err:
        proc = subprocess.Popen(
            cmd, cwd=cwd, env=env, stdout=out, stderr=err,
            stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL, **kwargs,
        )
        try:
            # communicate() applies the timeout to writing stdin as well as to the wait.
            proc.communicate(input=stdin_text.encode("utf-8") if stdin_text is not None else None, timeout=timeout)
            if not IS_WIN:
                _kill_tree(proc)  # background children left in the run's process group
            return proc.returncode, time.monotonic() - start, False
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            proc.wait()
            return None, time.monotonic() - start, True


def resolve_cli(name: str, override: str | None = None) -> str:
    """Absolute path of a CLI on PATH (handles .cmd shims on Windows)."""
    exe = override or os.environ.get(f"EVALS_{name.upper()}_BIN") or name
    found = shutil.which(exe)
    if not found:
        raise FileNotFoundError(f"{exe} not found on PATH")
    return found
