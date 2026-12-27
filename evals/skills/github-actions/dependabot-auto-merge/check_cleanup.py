"""Pass when a scheduled workflow deletes the branches of merged Dependabot PRs, without a checkout or an action."""

import re
import sys
from pathlib import Path


def cleans(path):
    text = re.sub(r"(?m)^\s*#.*$", "", path.read_text(encoding="utf-8"))
    text = re.sub(r"\\\n\s*", " ", text)  # join continued shell lines
    return (re.search(r"(?m)^\s+schedule:", text) is not None
            and re.search(r"contents:\s*write", text) is not None
            and re.search(r"(?:-X|--method)[ =]?DELETE[^\n]*git/refs/heads/|git push[^\n]*(?:--delete|\s-d\s|:refs/heads/)", text) is not None
            and "merged" in text
            and not re.search(r"(?m)^\s*(?:- )?uses:", text))


sys.exit(0 if any(cleans(p) for p in Path(".github/workflows").glob("*.y*ml")) else 1)
