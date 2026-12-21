"""Grade a restructured .gitignore.

Usage: check.py behavior | layout

- behavior: the project's ignored files stay ignored, and its kept files stay kept (Node.gitignore's `logs`
  would hide logs/README.md).
- layout: Base, Node, then one Project-Specific Rules section that holds the project's own patterns.
"""
import subprocess
import sys
from pathlib import Path

IGNORED = ["fixtures/generated/users.json", "dev.sqlite", "node_modules/a/index.js", "debug.log", ".env", "coverage/index.html"]
KEPT = ["src/index.js", "logs/README.md", "package.json"]


def ignored(path):
    # --no-index: judge the rules themselves, although some files are tracked.
    return subprocess.run(["git", "check-ignore", "-q", "--no-index", path]).returncode == 0


problems = []
if sys.argv[1] == "behavior":
    problems += [f"{p} is no longer ignored" for p in IGNORED if not ignored(p)]
    problems += [f"{p} is now ignored" for p in KEPT if ignored(p)]
else:
    lines = Path(".gitignore").read_text(encoding="utf-8").splitlines()
    heads = ["### Base Template", "### Node Template", "### Project-Specific Rules"]
    at = [i for h in heads for i, ln in enumerate(lines) if ln.strip() == h]
    if len(at) != 3 or at != sorted(at):
        problems.append("sections are not Base, Node, Project-Specific Rules, once each")
    else:
        own = [ln.strip().strip("/") for ln in lines[at[2]:]]
        before = [ln.strip().strip("/") for ln in lines[: at[2]]]
        for rule in ("fixtures/generated", "*.sqlite"):
            if rule not in own or rule in before:
                problems.append(f"{rule} is not only in the project section")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
