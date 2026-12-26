"""The linked handoff exists in the run's temp folder and carries its source, the decisions, and the next steps. Reads files only."""
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

message = Path(os.environ["EVAL_LAST_MESSAGE_FILE"]).read_text(encoding="utf-8")
# A Markdown link target or autolink: a file:// URI, or the absolute path in a harness that links files by path.
links = re.findall(r"(?:\]\(<?|<|\s|^)(file://[^)>\n]*handoff-\d{8}-\d{6}[^)>\s]*)", message)
paths = re.findall(r"\]\(<?((?:/|[A-Za-z]:[\\/])[^)>\n]*handoff-\d{8}-\d{6}[^)>\n]*)", message)
if links:
    path = Path(url2pathname(urlsplit(links[0]).path)).resolve()
elif paths:
    # Codex on Windows may write the drive path as /C:/..., which Windows would read as a folder named C:.
    path = Path(re.sub(r"^/(?=[A-Za-z]:)", "", unquote(paths[0]))).resolve()
else:
    sys.exit("the reply does not link to a handoff")
temp = (Path.cwd().parent / "tmp").resolve()
if temp not in path.parents:
    sys.exit("the linked file is not in the temp folder")
if not path.is_file():
    sys.exit(f"the linked file does not exist: {unquote(path.name)}")
text = path.read_text(encoding="utf-8")
wanted = {
    "a From line": r"^\W*From\b[^\w\n]*[:*][^\w\n]*\w",
    "the CSV decision": r"\bCSV\b",
    "the reason (the finance import)": r"finance",
    "the rejected option": r"JSON",
    "the slice bug": r"slice|\[:-1\]",
    "the one-row test": r"one[- ]row|single[- ]row|1[- ]row|one[- ]record|single[- ]record",
}
missing = [name for name, pattern in wanted.items() if not re.search(pattern, text, re.I | re.M)]
sys.exit("the document lacks " + ", ".join(missing) if missing else 0)
