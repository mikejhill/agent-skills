"""Pass when import-linter contracts protect the core and poe check runs them.

Usage: check.py {contract|wired}
"""

import re
import sys
import tomllib
from pathlib import Path


def load():
    """Parse pyproject.toml, or return {} when it is missing or invalid."""
    try:
        return tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def contract_ok(data):
    """A forbidden or layers contract keeps core away from adapters and cli."""
    linter = data.get("tool", {}).get("importlinter", {})
    for contract in linter.get("contracts", []):
        kind = contract.get("type")
        if kind == "forbidden":
            sources = " ".join(contract.get("source_modules", []))
            forbidden = " ".join(contract.get("forbidden_modules", []))
            if "core" in sources and "adapters" in forbidden and "cli" in forbidden:
                return True
        if kind == "layers":
            layers = [str(layer) for layer in contract.get("layers", [])]
            text = " ".join(layers)
            if "core" in text and "adapters" in text and "cli" in text:
                core = next(i for i, layer in enumerate(layers) if "core" in layer)
                above = " ".join(layers[:core])
                if "adapters" in above and "cli" in above:
                    return True
    return False


def wired_ok(data):
    """import-linter is a dev dependency and poe check reaches lint-imports."""
    dev = " ".join(data.get("dependency-groups", {}).get("dev", []))
    tasks = data.get("tool", {}).get("poe", {}).get("tasks", {})
    if "import-linter" not in dev:
        return False

    def runs_linter(name, seen):
        if name in seen or name not in tasks:
            return False
        seen.add(name)
        task = tasks[name]
        if isinstance(task, str):
            return "lint-imports" in task
        if "cmd" in task:
            return "lint-imports" in task["cmd"]
        steps = task.get("sequence", [])
        for step in steps:
            ref = step if isinstance(step, str) else step.get("ref", step.get("cmd", ""))
            if "lint-imports" in ref or runs_linter(re.sub(r"\s.*", "", ref), seen):
                return True
        return False

    return runs_linter("check", set())


CHECKS = {"contract": contract_ok, "wired": wired_ok}
sys.exit(0 if CHECKS[sys.argv[1]](load()) else 1)
