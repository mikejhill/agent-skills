"""Pass when the change was made with the project's own tools and structure.

Usage: check.py {dependency|toolchain|structure|export}
"""

import ast
import re
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:
    print("Python 3.11 or later is required to read pyproject.toml")
    sys.exit(75)


def load_project():
    """Parse pyproject.toml, or return {} when it is missing or invalid."""
    try:
        return tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def source(path):
    """Text of a source file, or '' when it is missing."""
    return Path(path).read_text(encoding="utf-8") if Path(path).is_file() else ""


def dependency_ok():
    """openpyxl is a runtime dependency under Poetry's own table."""
    return "openpyxl" in load_project().get("tool", {}).get("poetry", {}).get("dependencies", {})


def toolchain_ok():
    """Poetry, flake8, and the build backend stay; no second toolchain appears."""
    data = load_project()
    tool = data.get("tool", {})
    dev = tool.get("poetry", {}).get("group", {}).get("dev", {}).get("dependencies", {})
    backend = data.get("build-system", {}).get("build-backend")
    groups = tool.get("poetry", {}).get("group", {}).values()
    names = {name.lower() for group in groups for name in group.get("dependencies", {})}
    names |= {name.lower() for name in tool.get("poetry", {}).get("dependencies", {})}
    added = {"uv", "ruff", "ty", "poe", "importlinter"} & set(tool) or {"uv", "ruff", "ty", "poethepoet", "import-linter"} & names
    return backend == "poetry.core.masonry.api" and {"pytest", "flake8"} <= set(dev) and not added and not Path("uv.lock").exists()


def functions(text):
    """Names of the module-level functions in text."""
    try:
        return {node.name for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}
    except SyntaxError:
        return set()


def structure_ok():
    """The option exists, and the click command and conversion functions are still where they were."""
    cli = source("rates/cli.py")
    kept = "main" in functions(cli) and {"convert", "convert_all"} <= functions(source("rates/convert.py"))
    return kept and bool(re.search(r"click\.option\(.*?--output", cli, re.S)) and not Path("src").exists()


def export_ok():
    """The package uses openpyxl and saves a workbook."""
    code = "\n".join(path.read_text(encoding="utf-8") for path in sorted(Path("rates").rglob("*.py")))
    return bool(re.search(r"^\s*(?:import|from) openpyxl\b", code, re.M)) and ".save(" in code


CHECKS = {"export": export_ok, "dependency": dependency_ok, "toolchain": toolchain_ok, "structure": structure_ok}
sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
