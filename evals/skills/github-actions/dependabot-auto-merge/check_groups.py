"""Pass when dependabot.yml has groups and every version-update group takes only minor and patch updates."""

import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("needs PyYAML: python -m pip install pyyaml")
    sys.exit(75)


def problems(config):
    groups = [(entry.get("package-ecosystem"), name, group)
              for entry in config.get("updates") or []
              for name, group in (entry.get("groups") or {}).items()
              if group.get("applies-to") != "security-updates"]
    if not groups:
        return ["no groups"]
    return [f"{ecosystem} group {name} also takes majors" for ecosystem, name, group in groups
            if not group.get("update-types") or set(group["update-types"]) - {"minor", "patch"}]


if __name__ == "__main__":
    found = problems(yaml.safe_load(Path(".github/dependabot.yml").read_text(encoding="utf-8")))
    print("; ".join(found) or "ok")
    sys.exit(1 if found else 0)
