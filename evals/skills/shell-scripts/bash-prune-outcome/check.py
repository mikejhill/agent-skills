"""Pass when the prune-backups Bash script meets one structural expectation. Reads it, never runs it.

Usage: check.py {strict|keep-validated|options|traps|stderr|main}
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
    """The -k value is tested against a pattern that covers the whole value."""
    digits = r"(?:\[[01]-9\]|\[\[:digit:\]\])"
    whole_regex = rf"=~\s*\^\(?(?:0\||{digits}|\d)[^\s]*\$"
    whole_glob = r"\*\[(?:!|\^)(?:0-9|\[:digit:\])\]\*"
    return options(text) and bool(re.search(whole_regex, text) or re.search(whole_glob, text))


def options(text):
    """The script takes -k with a value and -n, and removes files."""
    parsed = re.search(r"getopts\s+['\"]?:?\w*k:", text) or re.search(r"^\s*-k\b[^\n]*\)", text, re.M)
    preview = re.search(r"getopts\s+['\"]?[\w:]*n(?!:)", text) or re.search(r"^\s*-n\b[^\n]*\)", text, re.M)
    return bool(parsed and preview and re.search(r"\brm\b|-delete\b|\bunlink\b", text))


def traps(text):
    """INT or TERM is trapped, and EXIT too when the script creates a temp file."""
    signals = " ".join(re.findall(r"^\s*trap\s+(.+)$", text, re.M))
    cleaned = "EXIT" in signals or "mktemp" not in text
    return cleaned and bool(re.search(r"\b(?:SIG)?(?:INT|TERM)\b", signals))


def stderr(text):
    """At least one message is written to stderr."""
    return bool(re.search(r"(?:>&2|1>&2|>/dev/stderr)", text))


def main(text):
    """All work runs through main, called last with the arguments."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return bool(re.search(r"^\s*(?:function\s+)?main\s*\(\)", text, re.M)) and bool(lines) and lines[-1] == 'main "$@"'


CHECKS = {"strict": strict, "keep-validated": keep_validated, "options": options, "traps": traps, "stderr": stderr, "main": main}
sys.exit(0 if CHECKS[sys.argv[1]](load()) else 1)
