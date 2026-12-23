"""Per-run temp directories, process execution, and file snapshots."""

from __future__ import annotations

import json
import os
import re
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
# Without this, Windows opens a console window, which takes focus, for each program started from a process
# that has no console. The program gets a hidden console instead, and whatever it starts shares it.
NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WIN else 0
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


def new_run_dir(label: str, keep: bool = False) -> Path:
    """A fresh run directory with inherited permissions.

    tempfile.mkdtemp creates 0o700 directories, which Python 3.13+ on Windows enforces with an
    owner-only ACL that Codex's sandbox token cannot open, so plain mkdir is used instead.
    The folder records its owner (and whether --keep asked to keep it) before anything else
    goes in, so a sweep after a hard kill knows what it may remove.
    """
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in label)[:60]
    root = temp_root()
    while True:
        path = root / f"{safe}-{secrets.token_hex(4)}"
        try:
            path.mkdir()
        except FileExistsError:
            continue
        (path / OWNER_FILE).write_text(json.dumps({"pid": os.getpid(), "keep": keep}), encoding="utf-8")
        return path


OWNER_FILE = "owner.json"
# Where a run holds login copies: <run>/<folder>/<file>, plus its .orig twin and any
# half-written refresh (<file>.evals-<hex>). Nothing else in a run is treated as a login.
LOGIN_COPIES = (("claude-config", ".credentials.json"), ("codex-home", "auth.json"))
# The folders this runner creates (new_run_dir labels); nothing else in the root is swept.
RUN_DIR_NAME = re.compile(r"^(run|judge|codex-judge)-[0-9a-f]{8}$")
UNOWNED_GRACE_SECONDS = 24 * 3600


def _plain_dir(path: Path) -> bool:
    """A real directory: not a symlink, junction, or other reparse point."""
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if not stat.S_ISDIR(st.st_mode):
        return False
    return not (getattr(st, "st_file_attributes", 0) & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT


def _plain_file(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and not (getattr(st, "st_file_attributes", 0) & 0x400)


def _unlink(path: Path) -> None:
    """Delete a file, clearing a read-only flag if that is what stops it."""
    try:
        path.unlink(missing_ok=True)
    except PermissionError:
        if not _plain_file(path):
            raise  # never change a link target's permissions
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        path.unlink(missing_ok=True)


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


def _owner(path: Path):
    """The folder's owner record; {} if it has none; None if it is unreadable or not a plain file."""
    record = path / OWNER_FILE
    if not os.path.lexists(record):
        return {}
    if not _plain_file(record):
        return None
    try:
        owner = json.loads((path / OWNER_FILE).read_text(encoding="utf-8"))
        int(owner["pid"])
        return owner
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def record_child(run: Path, pid: int) -> None:
    """Note the CLI's process id in the run's owner record: it runs in its own process group
    and can outlive a killed runner, and the sweep must not pull the folder from under it."""
    owner = _owner(run)
    if owner:
        owner["child"] = pid
        (run / OWNER_FILE).write_text(json.dumps(owner), encoding="utf-8")


def _login_copies(run: Path) -> list:
    """(copy, real-file key) for every login copy at the known places in a run folder."""
    found = []
    for folder, name in LOGIN_COPIES:
        home = run / folder
        if not _plain_dir(home):
            continue
        for f in home.iterdir():
            if f.name == name or f.name == name + ".orig" or f.name.startswith(name + ".evals-"):
                if f.is_file() and not f.is_symlink():
                    found.append((f, f"{folder}/{name}"))
    return found


def _recover_refresh(copy: Path, real: Path | None) -> bool:
    """Make sure an abandoned login copy holds nothing that would be lost. False means keep it.

    A copy that differs from what was lent (its .orig) with a usable refresh is saved to the
    real login when that file still holds what was lent. It is safe to delete once the real
    file holds the refresh, or holds something newer than what was lent.
    """
    original = copy.with_name(copy.name + ".orig")
    if not (_plain_file(copy) and _plain_file(original)):
        return True  # nothing to compare against (or a link): never written back
    now, then = copy.read_bytes(), original.read_bytes()
    if now == then or not _complete_json(now) or not _usable_refresh(now, then):
        return True
    if real is None:
        return False
    with _CRED_LOCK:
        try:
            if real.is_file() and real.read_bytes() == then:
                _sync_copy(copy, real)
            if not real.is_file():
                return False  # nowhere to save it: keep the copy rather than lose the only login
            current = real.read_bytes()
        except OSError:
            return False
    return current != then  # saved, or superseded by a newer login


def _sweep_one(path: Path, owner: dict, reals: dict, out: dict) -> None:
    copies = _login_copies(path)
    for copy, key in copies:
        if copy.name == key.split("/")[1] and not _recover_refresh(copy, reals.get(key)):
            out["failed"].append(f"{copy} (holds a token refresh that could not be saved to your login)")
            return  # keep the pair and the owner record; the next start tries again
    ok = True
    for copy, _ in copies:
        try:
            _unlink(copy)
            out["logins"] += 1
        except OSError:
            ok = False
            out["failed"].append(str(copy))
    if not ok or not owner or owner.get("keep"):
        return  # a locked copy keeps the whole folder, owner record included, for next time
    for child in path.iterdir():
        if child.name == OWNER_FILE:
            continue
        if _plain_dir(child):
            remove_tree(child)
            continue
        try:
            _unlink(child)  # a file or symlink; never followed
        except OSError:
            try:
                os.rmdir(child)  # a Windows junction: removes the link only
            except OSError:
                pass
    if any(c.name != OWNER_FILE for c in path.iterdir()):
        out["failed"].append(str(path))
        return
    record = (path / OWNER_FILE).read_bytes()
    _unlink(path / OWNER_FILE)
    try:
        path.rmdir()
    except OSError:
        (path / OWNER_FILE).write_bytes(record)  # still owned, so the next start retries it
        out["failed"].append(str(path))
        return
    out["folders"] += 1


def sweep_abandoned_runs(root: Path | None = None, reals: dict | None = None) -> dict:
    """Clean up after runs whose runner was killed: a run deletes its login copies in a
    `finally` block, which a hard kill (closed terminal, sleep, reboot) skips.

    Only folders this runner creates (run-, judge-, codex-judge-<8 hex>) count. A folder whose
    recorded runner is gone loses its login copies, and then the whole folder unless --keep
    asked to keep it. A folder without an owner record (from an older runner) only loses its
    login copies, once it is a day old. A copy holding a token refresh is saved to the real
    login in `reals` ({"claude-config/.credentials.json": path, ...}) first; if that fails the
    folder is kept for the next start. Every failure is reported and the sweep goes on.
    """
    root = root or temp_root()
    reals = reals or {}
    out = {"folders": 0, "logins": 0, "failed": []}
    now = time.time()
    for path in sorted(root.iterdir()):
        if not RUN_DIR_NAME.match(path.name) or not _plain_dir(path):
            continue
        owner = _owner(path)
        if owner is None:
            continue
        if owner:
            pid = int(owner["pid"])
            if pid == os.getpid() or _pid_alive(pid):
                continue
            child = owner.get("child")
            if isinstance(child, int) and _pid_alive(child):
                continue  # the runner died but its CLI is still working in the folder
        else:
            try:
                if now - path.stat().st_mtime <= UNOWNED_GRACE_SECONDS:
                    continue
            except OSError:
                continue
        try:
            _sweep_one(path, owner, reals, out)
        except OSError as exc:
            out["failed"].append(f"{path} ({exc.__class__.__name__})")
    return out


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
                           env=dict(os.environ, EVALS_STRAY_DIR=needle), capture_output=True, timeout=60,
                           creationflags=NO_WINDOW)
    elif shutil.which("pkill"):
        subprocess.run(["pkill", "-9", "-f", "--", needle], capture_output=True, timeout=30, creationflags=NO_WINDOW)


CLI_HOMES = ("codex-home", "claude-config")
MIN_FREE_BYTES = 5 * 1024**3  # room for the default 6 parallel runs (Codex runs reach about 440 MB each)


def low_disk(root: Path | None = None) -> str | None:
    """Why no new run may start, or None while the scratch drive has room."""
    free = shutil.disk_usage(root or temp_root()).free
    if free >= MIN_FREE_BYTES:
        return None
    return f"low disk space: {free / 1024**3:.1f} GB free, {MIN_FREE_BYTES / 1024**3:.0f} GB needed to start a run"


def trim_kept(run: Path) -> list:
    """Drop the temporary CLI homes from a kept run folder. They hold copies of the CLI's own
    files (Codex copies its 390 MB executable there), not evidence about the run. Returns the
    homes that could not be removed."""
    return [run / name for name in CLI_HOMES if _plain_dir(run / name) and not discard_tree(run / name)]


def discard_tree(path: Path, waits: tuple = (0.2, 1, 3)) -> bool:
    """Remove a folder, trying again while Windows still locks files of a process that just ended.

    A run folder's owner record goes last: without it, the startup sweep would skip what is left."""
    record = path / OWNER_FILE
    for wait in (*waits, None):
        for child in path.iterdir() if record.is_file() else ():
            if _plain_dir(child):
                remove_tree(child)
            elif child.name != OWNER_FILE:
                try:
                    _unlink(child)
                except OSError:
                    pass  # still in use: the check below keeps the record
        if not record.is_file() or not any(_plain_dir(c) or _plain_file(c) for c in path.iterdir() if c != record):
            remove_tree(path)
        if not path.exists():
            return True
        if wait is not None:
            time.sleep(wait)
    return False


def remove_tree(path: Path) -> None:
    def onerror(func, p, _exc):
        try:
            if not os.path.islink(p):
                os.chmod(p, 0o700)
            func(p)
        except (OSError, TypeError):  # TypeError: os.open needs flags; leave it, the caller checks
            pass

    shutil.rmtree(path, onerror=onerror)


def snapshot(workdir: Path) -> set:
    out = set()
    for root, dirs, files in os.walk(workdir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            out.add(Path(root, f).relative_to(workdir).as_posix())
    return out


JUDGE_ISOLATION = "judge-isolation.txt"


def record_judge_isolation(run_dir: Path, problem: str) -> None:
    """Note, in the run that asked for a verdict, that a judge call was not isolated."""
    with open(run_dir / JUDGE_ISOLATION, "a", encoding="utf-8") as fh:
        fh.write(problem + "\n")


def judge_isolation(run_dir: Path) -> str | None:
    """The isolation error recorded by any judge call for this run, or None."""
    marker = run_dir / JUDGE_ISOLATION
    if not marker.is_file():
        return None
    lines = marker.read_text(encoding="utf-8").splitlines()
    # A confirmed leak outranks missing evidence.
    return next((x for x in lines if "unverified" not in x), lines[0] if lines else "isolation: judge")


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
    """TMPDIR, TEMP, TMP, and XDG_DATA_HOME pointing into the disposable run directory.

    Anything the agent writes to the OS temp directory (a handoff file, a scratch clone) then
    stays out of the user's real temp folder and is removed with the run. On Windows the folder
    inherits the run directory's ACL (see new_run_dir: a 0o700 mkdir locks out Codex's sandbox);
    on POSIX it is 0o700. XDG_DATA_HOME does the same for persistent data, such as git worktrees
    a skill keeps outside the repository; the agent creates it when needed.
    """
    tmp = run_dir / "tmp"
    if os.name == "nt":
        tmp.mkdir(parents=True, exist_ok=True)
    else:
        tmp.mkdir(mode=0o700, parents=True, exist_ok=True)
    return {"TMPDIR": str(tmp), "TEMP": str(tmp), "TMP": str(tmp), "XDG_DATA_HOME": str(run_dir / "data")}


def provide_actionlint() -> str | None:
    """Put a ready actionlint on this process's PATH, which every run inherits; return a warning on failure.

    Without it, agents compile actionlint from Go source in each run, and Codex's sandbox on
    Windows blocks `uvx`. The version is the one CI pins; the copy stays in the scratch root.
    """
    if shutil.which("actionlint"):
        return None
    pins = Path(__file__).resolve().parents[2] / ".github" / "ci" / "requirements.txt"
    pin = re.search(r"(?m)^actionlint-py==(\S+)", pins.read_text(encoding="utf-8")) if pins.is_file() else None
    if not pin or not shutil.which("uv"):
        return "no actionlint for the agents: it is not on PATH, and uv or the CI pin to fetch it is missing"
    tools = temp_root() / "tools" / f"actionlint-{pin.group(1)}"
    if not tools.is_dir():
        # Install beside the final folder, then rename, so another runner never sees half of it.
        part = tools.with_name(f"{tools.name}.{secrets.token_hex(4)}")
        part.parent.mkdir(exist_ok=True)
        try:
            proc = subprocess.run(["uv", "pip", "install", "--quiet", "--python", sys.executable, "--target", str(part), pin.group(0)],
                                  capture_output=True, text=True, timeout=180, creationflags=NO_WINDOW)
            if proc.returncode:
                return f"no actionlint for the agents: {proc.stderr.strip()[-300:]}"
            part.rename(tools)
        except (OSError, subprocess.TimeoutExpired) as exc:
            if not tools.is_dir():  # another runner may have finished first
                return f"no actionlint for the agents: {exc}"
        finally:
            shutil.rmtree(part, ignore_errors=True)
    os.environ["PATH"] = os.pathsep.join([str(tools / "bin"), os.environ.get("PATH", "")])
    return None if shutil.which("actionlint") else f"no actionlint for the agents: none in {tools / 'bin'}"


def run_git(workdir: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=workdir, env=git_env(), check=True, capture_output=True,
                   creationflags=NO_WINDOW)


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
                       capture_output=True, timeout=120, creationflags=NO_WINDOW)


def _kill_tree(proc: subprocess.Popen) -> None:
    if IS_WIN:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, creationflags=NO_WINDOW)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass


def run_process(cmd: list, *, cwd: Path, env: dict, stdin_text: str | None, timeout: int,
                stdout_path: Path, stderr_path: Path) -> tuple[int | None, float, bool]:
    """Run cmd, streaming output to files. Returns (exit code, seconds, timed_out)."""
    start = time.monotonic()
    kwargs = {"creationflags": NO_WINDOW | (subprocess.CREATE_NEW_PROCESS_GROUP if IS_WIN else 0),
              "start_new_session": not IS_WIN}
    with open(stdout_path, "wb") as out, open(stderr_path, "wb") as err:
        proc = subprocess.Popen(
            cmd, cwd=cwd, env=env, stdout=out, stderr=err,
            stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL, **kwargs,
        )
        record_child(stdout_path.parent, proc.pid)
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
