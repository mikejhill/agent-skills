import os

from evalkit import harness_claude, workspace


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
