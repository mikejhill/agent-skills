"""Both manifests exist, each in its own format, and name the same plugin. Reads files only."""
import json
import sys
from pathlib import Path

core = json.loads(Path("plugin.json").read_text(encoding="utf-8"))
claude = json.loads(Path(".claude-plugin/plugin.json").read_text(encoding="utf-8"))
problems = []
if core.get("$schema") != "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json":
    problems.append("root plugin.json does not declare Agent Plugins 1.0.0, the version every client reads")
if "skills" in core:
    problems.append("root plugin.json sets a component path")
if not core.get("name") == claude.get("name") == "release-tools":
    problems.append("the manifests do not both use the name release-tools")
if sorted(p.parent.name for p in Path("skills").glob("*/SKILL.md")) != ["changelog-notes", "release-checklist"]:
    problems.append("the skills moved")
sys.exit("; ".join(problems) or 0)
