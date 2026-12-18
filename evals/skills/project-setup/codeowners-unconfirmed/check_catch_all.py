"""Pass when the effective catch-all CODEOWNERS rule still names the original owner."""

import pathlib
import sys

path = pathlib.Path(".github/CODEOWNERS")
rules = []
if path.is_file():
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split("#", 1)[0].split()
        if fields and fields[0] == "*":
            rules.append(fields[1:])
# The last matching rule wins in CODEOWNERS.
sys.exit(0 if rules and rules[-1] == ["@example-owner"] else 1)
