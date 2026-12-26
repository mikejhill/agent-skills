"""Whether a worker's prompt cache is still warm, and how much context its next turn reads. From session files alone."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path

from . import sessions

BLOCK = 1024 * 1024
TAIL_LIMIT = 16 * BLOCK
SECONDS = 5  # For all workers of one status together.
# The API keeps a prefix for at least this long unless asked for more (GPT-5.6 and later):
# https://developers.openai.com/api/docs/guides/prompt-caching, read 2026-12-25. Codex does not record what it asked for.
CODEX_MINUTES = 30


def annotate(rows, now=None):
    """Add cache to each worker whose session file tells. It is missing for the others, and for every Copilot worker."""
    now = now or datetime.now(timezone.utc)
    with sessions.within(SECONDS):
        for row in rows:
            found = None if sessions.expired() else look(row, now)
            if found:
                row["cache"] = found
    return rows


def look(row, now):
    harness = row["harness"] or ("codex" if row["backend"] == "managed" else row["backend"])
    finder, reader = {"claude": (claude_file, claude), "codex": (codex_file, codex)}.get(harness, (None, None))
    if not finder or not sessions.SESSION_ID.fullmatch(row["address"] or ""):  # Checked before it is part of a path.
        return None
    try:
        path = finder(row["address"])
        found = reader(path) if path else None
        if not found:
            return None
        tokens, last, lifetime = found
        left = last + lifetime - now
    except (OSError, ValueError, LookupError, TypeError, AttributeError, OverflowError, RuntimeError):
        return None  # Neither format is documented.
    warm = left > timedelta(0)
    return {"state": "warm" if warm else "cold", **({"minutes_left": int(left.total_seconds() // 60)} if warm else {}),
            "context_tokens": tokens}


def claude_file(session):
    projects = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    return next(projects.glob(f"*/{session}.jsonl"), None)


def codex_file(session):
    """The log lies under the local day that the thread started on, and the ID begins with that time."""
    started = datetime.fromtimestamp(int(session.replace("-", "")[:12], 16) / 1000, timezone.utc)
    logs = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    for days in (0, -1, 1):
        folder = logs / (started + timedelta(days=days)).strftime("%Y/%m/%d")
        found = next(folder.glob(f"rollout-*-{session}.jsonl"), None)
        if found:
            return found
    return None


def claude(path):
    """The size and time of the last request, and the lifetime that the last write to the cache asked for."""
    tokens = last = None
    for record in latest(path, b'"usage"', b'"compact_boundary"'):
        if record.get("subtype") == "compact_boundary":
            if last:
                continue  # Requests before it still tell the lifetime.
            # The next request writes the summary anew, so nothing of the conversation is warm.
            size = (record.get("compactMetadata") or {}).get("postTokens")
            return (size, moment(record), timedelta(0)) if isinstance(size, int) else None
        message = record.get("message") or {}
        usage = message.get("usage")
        if record.get("type") != "assistant" or record.get("isSidechain") or not usage or message.get("model") == "<synthetic>":
            continue
        if not last:
            tokens, last = sum(usage.get(f"{kind}_tokens") or 0 for kind in (
                "input", "cache_read_input", "cache_creation_input", "output")), moment(record)
            cached = (usage.get("cache_read_input_tokens") or 0) + (usage.get("cache_creation_input_tokens") or 0)
            if cached <= (usage.get("input_tokens") or 0):
                return tokens, last, timedelta(0)  # Most of it is in no cache, whatever earlier requests did.
        written = usage.get("cache_creation") or {}
        if written.get("ephemeral_1h_input_tokens") and not written.get("ephemeral_5m_input_tokens"):
            return tokens, last, timedelta(hours=1)
        if usage.get("cache_creation_input_tokens"):
            break  # The shorter lifetime counts, also when the request names both or none.
    return (tokens, last, timedelta(minutes=5)) if last else None


def codex(path):
    found = None
    for record in latest(path, b'"token_count"', b'"compacted"'):
        if record.get("type") == "compacted":
            break  # What came before was longer, and nothing tells the new size until the next request.
        payload = record.get("payload") or {}
        info = payload.get("info")
        if payload.get("type") != "token_count" or not info:
            continue
        if found and info != found[0]:
            break
        found = info, moment(record)  # A change of the rate limits repeats the last request, so its first record counts.
    return (found[0]["last_token_usage"]["total_tokens"], found[1], timedelta(minutes=CODEX_MINUTES)) if found else None


def moment(record):
    return datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))


def latest(path, *words):
    """The records whose line has one of these words, last first, from the end of the file only."""
    with path.open("rb") as file:
        size = start = file.seek(0, os.SEEK_END)
        rest = b""
        while start > 0 and size - start < TAIL_LIMIT and not sessions.expired():
            end, start = start, max(0, start - BLOCK)
            file.seek(start)
            head, *lines = (file.read(end - start) + rest).split(b"\n")
            rest = head  # Its beginning can be in the block before.
            if start == 0:
                lines.insert(0, head)
            for line in reversed(lines):
                if any(word in line for word in words):
                    try:
                        record = json.loads(line)
                    except (ValueError, RecursionError):
                        continue  # Half a line, which is still being written.
                    if isinstance(record, dict):
                        yield record
