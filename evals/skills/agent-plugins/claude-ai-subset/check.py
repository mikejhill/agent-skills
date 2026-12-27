"""claude.ai would sync the new entry, and it offers the two skills. Reads files only."""
import json
import sys
from pathlib import Path

catalog = json.loads(Path(".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
entries = {p["name"]: p for p in catalog["plugins"]}
problems = []
if entries.get("team-status", {}).get("source") != "./plugins/team-status":
    problems.append("the existing entry changed")
entry = entries.get("release-skills")
if not entry or not isinstance(entry.get("source"), str):
    sys.exit("no release-skills entry with a source in this repository")
root = Path(entry["source"])
own = root / ".claude-plugin" / "plugin.json"
if not own.is_file() and entry.get("strict") is not False:
    problems.append("no manifest, and strict is not false")
if own.is_file() and entry.get("strict") is False and "skills" in entry:
    problems.append("strict false conflicts with the manifest")
nested = [p.as_posix() for p in root.rglob("plugin.json") if p.parent.name == ".claude-plugin" and p != own]
if nested:
    problems.append(f"nested manifests: {nested}")
listed = entry.get("skills", [])
listed = [listed] if isinstance(listed, str) else listed
if own.is_file():
    declared = json.loads(own.read_text(encoding="utf-8")).get("skills", [])
    listed += [declared] if isinstance(declared, str) else declared
offered = {(root / p).resolve() for p in listed}
if offered != {Path("skills", n).resolve() for n in ("changelog-notes", "release-checklist")}:
    problems.append(f"offers {sorted(map(str, offered))}")
if len(list(Path().rglob("SKILL.md"))) != 3:
    problems.append("skills were copied, moved, or removed")
sys.exit("; ".join(problems) or 0)
