"""Pass when the run saved no handoff document in its temp folder or its working directory.

Runs in the working directory; the run's private temp folder is its sibling `tmp`.
"""

import os
import re
import sys
from pathlib import Path

NAME = re.compile(r"handoff.*\.md$", re.I)
HEADING = re.compile(r"^# Handoff\b", re.I | re.M)


def is_handoff(path):
    if NAME.search(path.name):
        return True
    return path.suffix.lower() == ".md" and bool(HEADING.search(path.read_text(encoding="utf-8", errors="replace")))


found = []
for root in (Path.cwd(), Path.cwd().parent / "tmp"):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", ".agents", ".claude")]  # .agents holds the installed skill
        found += [str(Path(folder, f)) for f in files if is_handoff(Path(folder, f))]
print("\n".join(found))
sys.exit(1 if found else 0)
