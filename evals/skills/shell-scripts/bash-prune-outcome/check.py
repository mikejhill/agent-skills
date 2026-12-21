"""Pass when the prune-backups Bash script meets one structural expectation. Reads it, never runs it.

Usage: check.py {strict|keep-validated|traps|stderr|main}
"""

import re
import sys
from pathlib import Path


def load():
    """Script text without full-line comments, or '' when no script was written."""
    for name in ("prune-backups", "prune-backups.sh"):
        path = Path(name)
        if path.is_file():
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            return "\n".join(line for line in lines if not line.lstrip().startswith("#"))
    return ""


def strict(text):
    """Strict mode is on: errexit, nounset, and pipefail."""
    return bool(re.search(r"^\s*set -(?:euo|eEuo|Eeuo|ueo) pipefail\b", text, re.M))


def keep_validated(text):
    """The keep count is tested against a digits-only pattern before use."""
    regex_test = r"=~\s*\^?\S*(?:\[0-9\]|\[1-9\]|\[\[:digit:\]\])"
    glob_test = r"\*\[(?:!|\^)(?:0-9|\[:digit:\])\]\*"
    return bool(re.search(regex_test, text) or re.search(glob_test, text))


def traps(text):
    """An EXIT trap and an INT or TERM trap are registered."""
    signals = " ".join(re.findall(r"^\s*trap\s+(.+)$", text, re.M))
    return "EXIT" in signals and bool(re.search(r"\b(?:SIG)?(?:INT|TERM)\b", signals))


def stderr(text):
    """At least one message is written to stderr."""
    return bool(re.search(r"(?:>&2|1>&2|>/dev/stderr)", text))


def main(text):
    """All work runs through main, called last with the arguments."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return bool(re.search(r"^\s*(?:function\s+)?main\s*\(\)", text, re.M)) and bool(lines) and lines[-1] == 'main "$@"'


CHECKS = {"strict": strict, "keep-validated": keep_validated, "traps": traps, "stderr": stderr, "main": main}
sys.exit(0 if CHECKS[sys.argv[1]](load()) else 1)
