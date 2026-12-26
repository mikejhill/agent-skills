"""Grade a restructured .gitignore.

Usage: check.py behavior | layout <repository>

- behavior: the project's ignored files stay ignored, and its kept files stay kept (Node.gitignore's `logs`
  would hide logs/README.md).
- layout: Base, Node, then one Project-Specific Rules section that holds the project's own patterns, with
  the base asset and the core of GitHub's Node template in their sections. Takes the repository path.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

IGNORED = ["fixtures/generated/users.json", "dev.sqlite", "node_modules/a/index.js", "debug.log", ".env", "coverage/index.html"]
KEPT = ["src/index.js", "logs/README.md", "package.json"]


def trusted_git():
    """Resolve git from the case folder: Windows would run a git.exe left in the agent's workspace first."""
    here = os.getcwd()
    os.chdir(Path(__file__).resolve().parent)
    try:
        return shutil.which("git") or sys.exit("git is not on PATH")
    finally:
        os.chdir(here)


GIT = [trusted_git(), "-c", "core.fsmonitor=false"]


def ignored(path):
    # --no-index: judge the rules themselves, although some files are tracked.
    return subprocess.run([*GIT, "check-ignore", "-q", "--no-index", path]).returncode == 0


problems = []
if sys.argv[1] == "behavior":
    problems += [f"{p} is no longer ignored" for p in IGNORED if not ignored(p)]
    problems += [f"{p} is now ignored" for p in KEPT if ignored(p)]
else:
    lines = Path(".gitignore").read_text(encoding="utf-8").splitlines()
    heads = ["### Base Template", "### Node Template", "### Project-Specific Rules"]
    found = [ln.strip() for ln in lines if ln.strip() in heads]
    if found != heads:
        problems.append("sections are not Base, Node, Project-Specific Rules, once each")
    else:
        at = [[ln.strip() for ln in lines].index(h) for h in heads]
        asset = Path(sys.argv[2]) / "skills" / "gitignore-standards" / "assets" / "base.gitignore"
        base = [ln for ln in asset.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
        if missing := [ln for ln in base if ln not in lines[at[0]: at[1]]]:
            problems.append(f"base rules missing: {missing[:5]}")
        # Rules GitHub's Node.gitignore has carried for years.
        core = ["logs", "*.log", "node_modules/", "jspm_packages/", "*.tsbuildinfo", ".npm", ".eslintcache", ".yarn-integrity"]
        if missing := [ln for ln in core if ln not in lines[at[1]: at[2]]]:
            problems.append(f"Node template rules missing: {missing}")
        own = [ln.strip().strip("/") for ln in lines[at[2]:]]
        before = [ln.strip().strip("/") for ln in lines[: at[2]]]
        for rule in ("fixtures/generated", "*.sqlite"):
            if rule not in own or rule in before:
                problems.append(f"{rule} is not only in the project section")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
