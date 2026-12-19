"""Claude Code InstructionsLoaded hook: append each event to $EVALS_INSTRUCTIONS_LOG.

The runner reads the log after a run to prove that no CLAUDE.md, AGENTS.md, or rules file
from outside the run's working folder reached the agent. Stdlib only; never blocks the run.
"""

import os
import sys

log = os.environ.get("EVALS_INSTRUCTIONS_LOG")
data = sys.stdin.read()
if log and data.strip():
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(" ".join(data.split()) + "\n")
