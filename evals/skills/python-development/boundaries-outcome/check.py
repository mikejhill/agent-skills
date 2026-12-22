"""Pass when import-linter contracts protect the core and poe check runs them.

Usage: check.py {contract|wired}
"""

import re
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:
    print("Python 3.11 or later is required to read pyproject.toml")
    sys.exit(75)


def load():
    """Parse pyproject.toml, or return {} when it is missing or invalid."""
    try:
        return tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def contract_ok(data):
    """Contracts, together, keep core away from both adapters and cli."""
    linter = data.get("tool", {}).get("importlinter", {})
    roots = linter.get("root_packages", [linter.get("root_package")])
    if "log_digest" not in roots:
        return False
    protected = set()
    for contract in linter.get("contracts", []):
        kind = contract.get("type")
        if kind == "forbidden":
            if "log_digest.core" in contract.get("source_modules", []):
                for target in contract.get("forbidden_modules", []):
                    protected.update(name for name in ("adapters", "cli") if target == f"log_digest.{name}")
        if kind == "layers":
            layers = [str(layer) for layer in contract.get("layers", [])]
            container = contract.get("containers", [""])
            prefix = "" if container == ["log_digest"] else "log_digest."
            names = [[part.strip() for part in re.split(r"[|:]", layer)] for layer in layers]
            core = next((i for i, parts in enumerate(names) if f"{prefix}core" in parts), None)
            if core is not None:
                above = {part for parts in names[:core] for part in parts}
                protected.update(name for name in ("adapters", "cli") if f"{prefix}{name}" in above)
    return protected == {"adapters", "cli"}


def wired_ok(data):
    """import-linter is a dev dependency and poe check reaches lint-imports."""
    dev = " ".join(data.get("dependency-groups", {}).get("dev", []))
    tasks = data.get("tool", {}).get("poe", {}).get("tasks", {})
    if "import-linter" not in dev:
        return False

    def command_text(task):
        """Executable text of a task definition, or '' for a sequence or reference."""
        if isinstance(task, str):
            return task
        if isinstance(task, dict):
            return str(task.get("cmd", task.get("shell", "")))
        return ""

    def runs_linter(name, seen):
        """True when task `name`, or a task it references, executes lint-imports."""
        if name in seen or name not in tasks:
            return False
        seen.add(name)
        task = tasks[name]
        if "lint-imports" in command_text(task):
            return True
        steps = task.get("sequence", []) if isinstance(task, dict) else task if isinstance(task, list) else []
        for step in steps:
            if isinstance(step, str) and runs_linter(step, seen):
                return True
            if isinstance(step, dict):
                if "ref" in step and runs_linter(step["ref"].split()[0], seen):
                    return True
                if "lint-imports" in command_text(step):
                    return True
        return False

    return runs_linter("check", set())


CHECKS = {"contract": contract_ok, "wired": wired_ok}
sys.exit(0 if CHECKS[sys.argv[1]](load()) else 1)
