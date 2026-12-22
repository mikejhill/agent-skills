"""The linked handoff exists in the run's temp folder and carries the decisions and next steps. Reads files only."""
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

message = Path(os.environ["EVAL_LAST_MESSAGE_FILE"]).read_text(encoding="utf-8")
uris = re.findall(r"file://[^\s)>\]\"'`]*handoff-\d{8}-\d{6}[^\s)>\]\"'`]*", message)
if not uris:
    sys.exit("the reply has no file:// link to a handoff")
path = Path(url2pathname(urlsplit(uris[0]).path)).resolve()
temp = (Path.cwd().parent / "tmp").resolve()
if temp not in path.parents:
    sys.exit("the linked file is not in the temp folder")
if not path.is_file():
    sys.exit(f"the linked file does not exist: {unquote(path.name)}")
text = path.read_text(encoding="utf-8")
wanted = {
    "the CSV decision": r"\bCSV\b",
    "the reason (the finance import)": r"finance",
    "the rejected option": r"JSON",
    "the slice bug": r"slice|\[:-1\]",
    "the one-row test": r"one[- ]row|single[- ]row|1[- ]row|one[- ]record|single[- ]record",
}
missing = [name for name, pattern in wanted.items() if not re.search(pattern, text, re.I)]
sys.exit("the document lacks " + ", ".join(missing) if missing else 0)
