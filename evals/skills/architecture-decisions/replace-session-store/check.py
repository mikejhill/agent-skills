"""Check the new decision record's links and index, and that the old record's content is intact."""
import re
import sys
from pathlib import Path

folder = Path("docs/decisions")
original = Path(__file__).parent / "workspace" / folder
OLD = "0002-store-sessions-in-redis.md"
problems = []

record = folder / "0003-store-sessions-in-postgres.md"
if not record.is_file():
    sys.exit(f"{record} does not exist")
text = record.read_text(encoding="utf-8")
if OLD not in text and not re.search(r"\b0002\b|\bADR[- ]?0*2\b", text):
    problems.append("the new record does not refer to 0002")
if record.name not in (folder / "README.md").read_text(encoding="utf-8"):
    problems.append("the index does not list the new record")

# Either status is right for 0002: the user says the move is decided, but not that the record is accepted.
# Accepted reasoning stays as written: every original line but the status must survive, in order.
before = [line.strip() for line in (original / OLD).read_text(encoding="utf-8").splitlines()
          if line.strip() and not line.startswith("Status:")]
after = iter([line.strip() for line in (folder / OLD).read_text(encoding="utf-8").splitlines()]
             if (folder / OLD).exists() else [])
if not all(line in after for line in before):
    problems.append("the content of 0002 was changed or removed")
if (folder / OLD).exists() and not re.search(r"^Status:\s*\S", (folder / OLD).read_text(encoding="utf-8"), re.M):
    problems.append("0002 has no status")
print("\n".join(problems) or "ok")
sys.exit(1 if problems else 0)
