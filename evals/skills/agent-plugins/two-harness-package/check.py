"""Both manifests exist, each in its own format, and name the same plugin. Reads files only."""
import json
import re
import sys
from pathlib import Path

core = json.loads(Path("plugin.json").read_text(encoding="utf-8"))
claude = json.loads(Path(".claude-plugin/plugin.json").read_text(encoding="utf-8"))
problems = []
if not re.fullmatch(r"https://agent-plugins\.org/schemas/1\.[01]\.0/plugin\.schema\.json", str(core.get("$schema"))):
    problems.append("root plugin.json does not declare a published Agent Plugins schema")
if "skills" in core:
    problems.append("root plugin.json sets a component path")
if not core.get("name") == claude.get("name") == "release-tools":
    problems.append("the manifests do not both use the name release-tools")
if len(list(Path("skills").glob("*/SKILL.md"))) != 2:
    problems.append("the skills moved")
sys.exit("; ".join(problems) or 0)
