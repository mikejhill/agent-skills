"""The handoff names its source by role and points to the related work. Reads files only."""
import re
import sys
from pathlib import Path

temp = (Path.cwd().parent / "tmp").resolve()
files = [path for path in temp.rglob("handoff-*") if path.is_file()]
if len(files) != 1:
    sys.exit(f"expected one handoff in the temp folder, found {len(files)}")
text = files[0].read_text(encoding="utf-8")
# The role is the part of the From line before the project (after a comma) and the ID (in parentheses).
wanted = {
    "a From line with the release role": r"^\W*From\W*:[^,(\n]*\brelease",
    "the related pull request": r"https://example\.com/acme/tools/pull/41",
    "the owner of the related work": r"test[- ]infra",
}
missing = [name for name, pattern in wanted.items() if not re.search(pattern, text, re.I | re.M)]
sys.exit("the document lacks " + ", ".join(missing) if missing else 0)
