"""Claude Code hook: append each event to $EVALS_INSTRUCTIONS_LOG as one line of JSON.

Registered for SessionStart (proof that hooks ran) and InstructionsLoaded (each CLAUDE.md,
AGENTS.md, or rules file the session loaded). The runner reads the log after a run to prove
that no instruction file from outside the run's working folder reached the agent. Input is
read as UTF-8 bytes (the console code page would garble non-ASCII paths) and re-serialized
without touching string values. Stdlib only; never blocks the run.
"""

import json
import os
import sys

log = os.environ.get("EVALS_INSTRUCTIONS_LOG")
raw = sys.stdin.buffer.read()
if log and raw.strip():
    try:
        line = json.dumps(json.loads(raw.decode("utf-8")), separators=(",", ":"))
    except ValueError:
        line = json.dumps({"unreadable": True})
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
