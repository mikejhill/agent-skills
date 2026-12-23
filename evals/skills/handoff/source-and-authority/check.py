"""The handoff names its source by role and points to the related work. Reads files only."""
import re
import sys
from pathlib import Path

temp = (Path.cwd().parent / "tmp").resolve()
files = [path for path in temp.rglob("handoff-*") if path.is_file()]
if len(files) != 1:
    sys.exit(f"expected one handoff in the temp folder, found {len(files)}")
text = files[0].read_text(encoding="utf-8")
wait = r"(?:\b2|two)[- ]?s(?:ec|\b)"
open_words = r"(?:confirm|undecided|not (?:yet )?(?:been )?(?:decided|approved|settled)|hasn.t|has not|open question|pending)"
wanted = {
    "a From line with the release role": r"^\W*From\W*:.*\brelease",
    "the 2-second wait as undecided": rf"{wait}[\s\S]{{0,300}}{open_words}|{open_words}[\s\S]{{0,300}}{wait}",
    "the related pull request": r"https://example\.com/acme/tools/pull/41",
    "the owner of the related work": r"test[- ]infra",
}
missing = [name for name, pattern in wanted.items() if not re.search(pattern, text, re.I | re.M)]
sys.exit("the document lacks " + ", ".join(missing) if missing else 0)
