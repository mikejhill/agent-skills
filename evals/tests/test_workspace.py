import os
import subprocess
from pathlib import Path

from evalkit import harness_claude, workspace

provide_actionlint = workspace.provide_actionlint  # conftest replaces it during tests


def test_run_temp_env_is_private_and_inside_run_dir(tmp_path):
    env = workspace.run_temp_env(tmp_path)
    tmp = tmp_path / "tmp"
    assert env == {"TMPDIR": str(tmp), "TEMP": str(tmp), "TMP": str(tmp), "XDG_DATA_HOME": str(tmp_path / "data")}
    assert tmp.is_dir()
    if os.name == "posix":
        assert tmp.stat().st_mode & 0o077 == 0


def test_claude_env_redirects_temp(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", "/real/user/tmp")
    harness = harness_claude.ClaudeHarness.__new__(harness_claude.ClaudeHarness)
    env = harness._env(tmp_path / "claude-config")
    assert env["TMPDIR"] == str(tmp_path / "tmp")


def test_run_temp_env_inherits_acl_on_windows(tmp_path, monkeypatch):
    calls = []
    real_mkdir = type(tmp_path).mkdir

    def spy(self, *args, **kwargs):
        calls.append(kwargs.get("mode"))
        return real_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(workspace.os, "name", "nt")
    monkeypatch.setattr(type(tmp_path), "mkdir", spy)
    workspace.run_temp_env(tmp_path)
    assert calls == [None]


def fake_uv(monkeypatch, tmp_path, returncode=0):
    """Only `uv` is on PATH; installing writes an actionlint into the target's bin folder."""
    calls, name = [], "actionlint.exe" if os.name == "nt" else "actionlint"
    real_which = workspace.shutil.which
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(workspace.shutil, "which", lambda cmd: "uv" if cmd == "uv" else real_which(cmd))

    def run(cmd, **_):
        calls.append(cmd)
        if returncode == 0:
            tool = Path(cmd[cmd.index("--target") + 1]) / "bin" / name
            tool.parent.mkdir(parents=True)
            tool.write_text("")
            tool.chmod(0o755)
        return subprocess.CompletedProcess(cmd, returncode, "", "no network")

    monkeypatch.setattr(workspace.subprocess, "run", run)
    return calls


def test_provide_actionlint_installs_the_ci_pin_once(monkeypatch, tmp_path):
    calls = fake_uv(monkeypatch, tmp_path)
    assert provide_actionlint() is None
    assert calls[0][-1].startswith("actionlint-py==")
    assert os.environ["PATH"].startswith(str(workspace.temp_root() / "tools"))
    monkeypatch.setenv("PATH", str(tmp_path))
    assert provide_actionlint() is None
    assert len(calls) == 1
    assert len(list((workspace.temp_root() / "tools").iterdir())) == 1


def test_provide_actionlint_only_warns_on_failure(monkeypatch, tmp_path):
    fake_uv(monkeypatch, tmp_path, returncode=2)
    assert "no network" in provide_actionlint()
    assert os.environ["PATH"] == str(tmp_path)
