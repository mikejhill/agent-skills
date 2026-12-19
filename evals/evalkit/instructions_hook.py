"""Claude Code hook: save each event as its own file in the $EVALS_INSTRUCTIONS_LOG folder.

Registered for SessionStart (proof that hooks ran) and InstructionsLoaded (each CLAUDE.md,
AGENTS.md, or rules file the session loaded). The runner reads the folder after a run to prove
that no instruction file from outside the run's working folder reached the agent.

- One file per event: Claude Code runs hooks concurrently, and parallel appends to one file
  can lose an event on Windows.
- Input is read as UTF-8 bytes (the console code page would garble non-ASCII paths) and
  re-serialized without touching string values.
- The resolved target of `file_path` is recorded now, so a link the agent changes later
  cannot hide what was loaded.
- An empty or malformed payload is saved as an unreadable event, never dropped.

Stdlib only; never blocks the run.
"""

import json
import os
import secrets
import sys
import time

folder = os.environ.get("EVALS_INSTRUCTIONS_LOG")
if folder:
    raw = sys.stdin.buffer.read()
    try:
        event = json.loads(raw.decode("utf-8"))
        if not isinstance(event, dict):
            raise ValueError("not an object")
    except ValueError:
        event = {"unreadable": True}
    path = event.get("file_path")
    if isinstance(path, str) and path:
        event["resolved_path"] = os.path.realpath(path)
    name = f"{time.time_ns()}-{os.getpid()}-{secrets.token_hex(4)}.json"
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "x", encoding="utf-8") as fh:
        fh.write(json.dumps(event, separators=(",", ":")))
