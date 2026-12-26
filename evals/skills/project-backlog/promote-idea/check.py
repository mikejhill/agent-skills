"""One spec with the required sections and the idea's requirements, moved out of the backlog, nothing built. Reads files only."""
import re
import sys
from pathlib import Path

specs = [p for p in Path("specs").glob("*/spec.md") if p.parent.name != "archive"]
backlog = Path("specs/project-backlog.md").read_text(encoding="utf-8")
problems = []
if len(specs) != 1:
    sys.exit(f"expected one specs/<slug>/spec.md, found {len(specs)}")
if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", specs[0].parent.name):
    problems.append("the folder name is not kebab-case")
spec = specs[0].read_text(encoding="utf-8")
headings = re.findall(r"^## (.+?)\s*$", spec, re.M)
wanted = ["problem", "scope", "goals", "use cases", "requirements", "proposed design"]
found = [next((i for i, h in enumerate(headings) if h.lower().startswith(w)), None) for w in wanted]
if None in found:
    problems.append("missing sections: " + ", ".join(w for w, i in zip(wanted, found, strict=True) if i is None))
elif found != sorted(found):
    problems.append("sections are out of order")
ideas = [t.lower() for t in re.findall(r"^### (.+?)\s*$", backlog, re.M)]
if any(t.startswith("csv export") for t in ideas):
    problems.append("the promoted idea is still in the backlog")
if not {"dark theme", "watch mode"} <= set(ideas):
    problems.append("another idea was lost")
if not re.search(r"column[^.\n]{0,60}order|order[^.\n]{0,60}column", spec, re.I):
    problems.append("the column order requirement is gone")
if not re.search(r"memory|stream|row by row|one row at a time|incremental|chunk", spec, re.I):
    problems.append("the large-report requirement is gone")
fixture = Path(__file__).parent / "workspace" / "report.py"
if Path("report.py").read_text(encoding="utf-8") != fixture.read_text(encoding="utf-8"):
    problems.append("report.py changed")
if [p.name for p in Path().rglob("*.py")] != ["report.py"]:
    problems.append("code was added")
sys.exit("; ".join(problems) or 0)
