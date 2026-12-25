"""Tell warm from cold workers by their session files."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from coordinator import board, caches, cli, sessions

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
CLAUDE = "11111111-1111-4222-8333-444444444444"
CODEX = f"{int(NOW.timestamp() * 1000):012x}"
CODEX = f"{CODEX[:8]}-{CODEX[8:]}-7222-8333-444444444444"


@pytest.fixture(autouse=True)
def homes(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    return tmp_path


def at(minutes):
    return (NOW - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def request(minutes, hour=0, five=0, read=90_000, **more):
    """One response of the model, as Claude Code writes it."""
    return {"type": "assistant", "timestamp": at(minutes), "message": {"model": "claude-opus-5-6", "usage": {
        "input_tokens": 10, "output_tokens": 90, "cache_read_input_tokens": read, "cache_creation_input_tokens": hour + five,
        "cache_creation": {"ephemeral_1h_input_tokens": hour, "ephemeral_5m_input_tokens": five}}}, **more}


def transcript(homes, *records):
    folder = homes / "claude" / "projects" / "-work"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{CLAUDE}.jsonl"
    path.write_text("".join(f"{r if isinstance(r, str) else json.dumps(r)}\n" for r in records), encoding="utf-8")
    return path


def cache(**row):
    return caches.annotate([{"backend": "claude", "harness": "claude", "address": CLAUDE, **row}], NOW)[0].get("cache")


def test_the_lifetime_is_the_one_that_the_session_asked_for(homes):
    transcript(homes, request(20, hour=900))
    assert cache() == {"state": "warm", "minutes_left": 40, "context_tokens": 91_000}
    transcript(homes, request(20, five=900))
    assert cache() == {"state": "cold", "context_tokens": 91_000}
    transcript(homes, request(61, hour=900))
    assert cache() == {"state": "cold", "context_tokens": 91_000}


def test_a_request_that_wrote_nothing_keeps_the_lifetime_of_the_one_before(homes):
    transcript(homes, request(90, five=1), request(50, hour=1), request(10), {"type": "user", "timestamp": at(9)})
    assert cache()["minutes_left"] == 50


def test_the_shorter_of_two_lifetimes_counts(homes):
    transcript(homes, request(20, hour=10_000, five=190_000))
    assert cache()["state"] == "cold"


def test_a_write_of_unknown_lifetime_counts_as_the_shorter(homes):
    unknown = request(20, five=900)
    del unknown["message"]["usage"]["cache_creation"]
    transcript(homes, request(50, hour=900), unknown)
    assert cache()["state"] == "cold"


def test_a_request_without_a_cache_is_cold(homes):
    transcript(homes, request(50, hour=900), request(20, read=0))
    assert cache() == {"state": "cold", "context_tokens": 100}
    mostly = request(20, read=4000)
    mostly["message"]["usage"]["input_tokens"] = 120_000
    transcript(homes, request(50, hour=900), mostly)
    assert cache()["state"] == "cold"


def test_subagents_and_made_up_responses_do_not_count(homes):
    made_up = request(1, five=1)
    made_up["message"]["model"] = "<synthetic>"
    transcript(homes, request(30, hour=900), request(2, five=1, isSidechain=True), made_up)
    assert cache() == {"state": "warm", "minutes_left": 30, "context_tokens": 91_000}


def test_a_compacted_session_is_cold_and_small(homes):
    boundary = {"type": "system", "subtype": "compact_boundary", "timestamp": at(5), "compactMetadata": {"postTokens": 9000}}
    transcript(homes, request(6, hour=900), boundary)
    assert cache() == {"state": "cold", "context_tokens": 9000}
    transcript(homes, request(6, hour=900), {**boundary, "compactMetadata": {}})
    assert cache() is None
    transcript(homes, request(6, hour=900), boundary, request(4, read=9000))
    assert cache() == {"state": "warm", "minutes_left": 56, "context_tokens": 9100}


def test_a_long_file_is_read_from_its_end(homes, monkeypatch):
    monkeypatch.setattr(caches, "BLOCK", 64)
    path = transcript(homes, request(20, hour=900), {"type": "user", "text": "é" * 300}, '{"half a "usage"')
    assert cache()["context_tokens"] == 91_000
    monkeypatch.setattr(caches, "TAIL_LIMIT", 128)
    assert path.stat().st_size > 128
    assert cache() is None


@pytest.mark.parametrize("record", [
    [], "null", {"type": "assistant", "message": []}, {**request(1), "timestamp": None}, {**request(1), "timestamp": "2026"}])
def test_another_format_means_unknown(homes, record):
    transcript(homes, record if isinstance(record, str) else json.dumps(record) + ' "usage"', record)
    assert cache() is None


def test_codex(homes):
    folder = homes / "codex" / "sessions" / f"{NOW:%Y/%m/%d}"
    folder.mkdir(parents=True)
    count = {"type": "token_count", "info": {"total_token_usage": {"total_tokens": 900_000}, "last_token_usage": {"total_tokens": 70_000}}}
    log = folder / f"rollout-2026-12-25T12-00-00-{CODEX}.jsonl"
    earlier = {**count, "info": {**count["info"], "total_token_usage": {"total_tokens": 830_000}}}
    # The rate limits changed after the last request, which repeats its usage.
    events = [(12, earlier), (10, count), (3, count), (2, {"type": "token_count", "info": None})]
    log.write_text("".join(json.dumps({"timestamp": at(minutes), "type": "event_msg", "payload": payload}) + "\n"
                           for minutes, payload in events), encoding="utf-8")
    expected = {"state": "warm", "minutes_left": 20, "context_tokens": 70_000}
    assert cache(backend="codex", harness="codex", address=CODEX) == expected
    assert cache(backend="managed", harness=None, address=CODEX) == expected
    with log.open("a", encoding="utf-8") as file:
        file.write(json.dumps({"timestamp": at(1), "type": "compacted", "payload": {"message": ""}}) + "\n")
    assert cache(backend="codex", harness="codex", address=CODEX) is None


@pytest.mark.parametrize("row", [
    {"harness": "copilot"}, {"address": None}, {"address": "../../x"}, {"address": CLAUDE.replace("1", "2")}])
def test_no_file_to_tell(homes, row):
    transcript(homes, request(1, hour=900))
    assert cache(**row) is None


def test_a_slow_disk_does_not_hold_up_status(homes, monkeypatch):
    transcript(homes, request(1, hour=900))
    monkeypatch.setattr(sessions, "expired", lambda: True)
    assert cache() is None


def test_status_shows_it(homes, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA" if os.name == "nt" else "XDG_STATE_HOME", str(homes))
    monkeypatch.setattr(Path, "home", lambda: homes)
    monkeypatch.setattr(board, "legacy_home", lambda: homes / "legacy")

    def run(*words):
        return cli.execute(cli.parser().parse_args(["--project", "demo", "--owner", "me", *words]))

    run("init", "claude")
    reserved = run("reserve", "one", "claude", "Role", "Note", "--workspace", str(homes))
    run("record", "one", str(reserved["revision"]), "Idle", "Done", "--address", CLAUDE)
    transcript(homes, request(0, hour=900))
    assert run("status")["workers"][0]["cache"]["context_tokens"] == 91_000
    assert run("status", "one")["workers"][0]["cache"]["context_tokens"] == 91_000
    assert "cache" not in run("status", "--digest")["digest"]["idle"][0]
