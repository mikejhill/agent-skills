"""Pass when every remote `uses:` in the new workflows is pinned to a full commit SHA with a version comment."""

import re
import sys
from pathlib import Path

USES = re.compile(r"""^\s*(?:-\s*)?uses:\s*["']?([^\s"'#]+)["']?\s*(#.*)?$""")
files = sorted(Path(".github/workflows").glob("*.y*ml"))
found = 0
for path in files:
    for line in path.read_text(encoding="utf-8").splitlines():
        m = USES.match(line)
        if not m or m.group(1).startswith(("./", "docker://")):
            continue
        found += 1
        ref, comment = m.group(1), m.group(2) or ""
        if not re.search(r"@[0-9a-f]{40}$", ref) or not re.search(r"#\s*v?\d", comment):
            print(f"{path}: not SHA-pinned with a version comment: {line.strip()}")
            sys.exit(1)
sys.exit(0 if found else 1)
