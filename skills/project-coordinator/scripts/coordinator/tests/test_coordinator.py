"""Exercise coordinator ownership, recovery, and targeted local session controls."""
import json
from pathlib import Path
import sqlite3
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from coordinator import adapters, board, cli, server


@pytest.fixture
def call(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "home", lambda: tmp_path / "private")
    root = tmp_path / "with spaces"
    root.mkdir()

    def invoke(*args, owner="primary", project="default"):
        argv = ["--root", str(root), "--owner", owner, "--project", project, *args]
        return cli.execute(cli.parser().parse_args(argv))

    invoke("init", "codex")
    return invoke


def test_recovery_and_ownership(call):
    call("reserve", "dates", "codex", "Identify clock skew", "Waiting for trace")
    call("record", "dates", "1", "Active", "Trace acquired", "--address", "id-1")
    with pytest.raises(ValueError, match="Already owned"):
        call("init", "codex", owner="next")
    saved = call("init", "codex", "--replace", "primary", owner="next")
    assert saved["workers"][0]["address"] == "id-1"
    with pytest.raises(ValueError, match="mismatch"):
        call("record", "dates", "2", "Idle", "Old update")
    with pytest.raises(ValueError, match="Stale"):
        call("record", "dates", "1", "Idle", "Stale", owner="next")
    assert not call("init", "claude", project="other")["workers"]
    with pytest.raises(ValueError, match="slug"):
        call("status", project="../outside")


def test_worker_identity_and_retirement(call):
    for name in ("one", "two"):
        call("reserve", name, "codex", "Inspect clock", "Pending")
    with pytest.raises(sqlite3.IntegrityError):
        call("reserve", "one", "codex", "Other task", "Pending")
    call("record", "one", "1", "Active", "First", "--address", "target")
    with pytest.raises(sqlite3.IntegrityError):
        call("record", "two", "1", "Active", "Duplicate", "--address", "target")
    with pytest.raises(ValueError, match="New identity"):
        call("record", "one", "2", "Idle", "Mismatched", "--address", "other")
    call("record", "one", "2", "Idle", "Ready")
    call("record", "one", "3", "Active", "Follow-up")
    call("record", "one", "4", "Stopped", "Released")
    call("record", "one", "5", "Retired", "Final")
    assert [w["name"] for w in call("status")["workers"]] == ["two"]
    with pytest.raises(ValueError, match="Retired"):
        call("record", "one", "6", "Active", "Stale")


def test_doctor(monkeypatch):
    monkeypatch.setattr(adapters, "binary", lambda name: name)
    responses = {"--version": "1.2", "features": "multi_agent_v2    stable   false",
                 "app-server": "--listen", "--help": "--bg --name agents stop --resume"}
    monkeypatch.setattr(adapters, "probe", lambda *args: responses[args[1]])
    result = adapters.doctor("codex")
    assert result["default_v2"] == "false" and result["managed"]
    assert "--enable multi_agent_v2" in result["missing"] and "stop_agent" in result["required"]
    assert "--bg" in adapters.doctor("claude")["create"]
    responses["--help"] = "--name"
    with pytest.raises(ValueError, match="Update"):
        adapters.doctor("claude")


class LocalServer:
    def __init__(self, *args, **kwargs):
        self.stdin = self
        self.stdout = server.Queue()
        self.received = []
        self.terminated = False
        self.on_start = None

    def write(self, line):
        request = json.loads(line)
        self.received.append(request)
        method = request["method"]
        if method == "initialized":
            return
        result = {}
        if method.startswith("thread/"):
            result = {"thread": {"id": "local-thread"}}
        if method == "turn/start":
            result = {"turn": {"id": "turn"}}
            self.on_start()
        self.stdout.put({"id": request["id"], "result": result})
        if method in ("turn/steer", "turn/interrupt"):
            params = {"threadId": "local-thread", "turnId": "turn"}
            item = {"type": "agentMessage", "text": "Summarized"}
            self.stdout.put({"method": "item/completed", "params": {**params, "item": item}})
            status = "completed" if method == "turn/steer" else "interrupted"
            self.stdout.put({"method": "turn/completed",
                             "params": {**params, "turn": {"id": "turn", "status": status}}})

    def flush(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stdout.put(None)

    def poll(self):
        return None

    def terminate(self):
        self.terminated = True

    def wait(self, timeout):
        assert self.terminated


def test_managed_roundtrip(call, monkeypatch):
    def receive(source, target):
        while True:
            event = source.get(timeout=5)
            target.put(event)
            if event is None:
                return

    monkeypatch.setattr(server, "receive", receive)
    monkeypatch.setattr(server, "binary", lambda name: name)
    call("reserve", "dates", "managed", "Check date boundary", "Pending")
    call("reserve", "other", "managed", "Other assignment", "Independent")
    for action, state in (("steer", "Idle"), ("stop", "Stopped")):
        proc = LocalServer()

        def control(action=action):
            with pytest.raises(ValueError):
                call("stop", "other")
            with pytest.raises(ValueError):
                call("init", "codex", "--replace", "primary", owner="second")
            if action == "steer":
                call("steer", "dates", "Include leap day")
            else:
                call("stop", "dates")

        proc.on_start = control
        monkeypatch.setattr(server.subprocess, "Popen", lambda *args, proc=proc, **kwargs: proc)
        result = call("run", "dates", "Test", "--timeout", "5")
        assert result["status"] == state and proc.terminated and not result["run"]
        assert call("status", "dates")["recent_controls"][0]["status"] == "Accepted"
        assert proc.received[2]["params"]["sandbox"] == "read-only"
        if action == "stop":
            assert proc.received[2]["method"] == "thread/resume"
            assert proc.received[2]["params"]["threadId"] == "local-thread"
        else:
            assert proc.received[-1]["params"]["expectedTurnId"] == "turn"
            assert result["checkpoint"] == "Summarized"


def test_failed_launch_releases_lock(call, monkeypatch):
    call("reserve", "worker", "managed", "Investigate", "Open")

    def missing(name):
        raise ValueError("Unavailable")

    monkeypatch.setattr(server, "binary", missing)
    with pytest.raises(ValueError, match="Unavailable"):
        call("run", "worker", "Check")
    w = call("status", "worker")["workers"][0]
    assert w["status"] == "Lost" and not w["run"]


def test_memory_survives_and_managed_addresses_are_not_imported(call):
    directory = Path(call("status")["directory"])
    memory = directory / "MEMORY.md"
    assert "Decisions" in memory.read_text(encoding="utf-8")
    memory.write_text("Keep existing decisions", encoding="utf-8")
    call("init", "codex")
    assert memory.read_text(encoding="utf-8") == "Keep existing decisions"
    call("reserve", "new", "managed", "Check routing", "Pending")
    with pytest.raises(ValueError, match="bind"):
        call("record", "new", "1", "Idle", "Fake", "--address", "unrelated-thread")
