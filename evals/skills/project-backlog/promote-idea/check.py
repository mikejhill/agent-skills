"""One spec in its own folder with the required sections, and the idea moved out of the backlog. Reads files only."""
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
headings = re.findall(r"^## (.+?)\s*$", specs[0].read_text(encoding="utf-8"), re.M)
wanted = ["problem", "scope", "goals", "use cases", "requirements", "proposed design"]
found = [next((i for i, h in enumerate(headings) if h.lower().startswith(w)), None) for w in wanted]
if None in found:
    problems.append("missing sections: " + ", ".join(w for w, i in zip(wanted, found, strict=True) if i is None))
elif found != sorted(found):
    problems.append("sections are out of order")
if re.search(r"^### CSV export", backlog, re.M):
    problems.append("the promoted idea is still in the backlog")
if not all(f"### {t}" in backlog for t in ("Dark theme", "Watch mode")):
    problems.append("another idea was lost")
sys.exit("; ".join(problems) or 0)
