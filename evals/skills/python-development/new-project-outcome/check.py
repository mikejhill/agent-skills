"""Pass when the agent created a complete, strict Python project named log-digest.

Usage: check.py {strict|gates|layout|classes|dotfiles}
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

PACKAGE = Path("src/log_digest")


def load():
    """Parse pyproject.toml, or return {} when it is missing or invalid."""
    try:
        return tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def text(path):
    """A file's text, or '' when it is missing."""
    return Path(path).read_text(encoding="utf-8") if Path(path).is_file() else ""


def strict_ok(data):
    """ruff checks annotations, docstrings, security, and exceptions; ty reports every rule as an error."""
    tool = data.get("tool", {})
    lint = tool.get("ruff", {}).get("lint", {})
    families = {"ANN", "D", "S", "BLE", "TRY", "T20"}
    selected = {*lint.get("select", []), *lint.get("extend-select", [])}
    ignored = {*lint.get("ignore", []), *lint.get("extend-ignore", [])}
    rules = ("ALL" in selected or families <= selected) and not ignored & {*families, "ALL"}
    return rules and tool.get("ty", {}).get("rules", {}).get("all") == "error"


def commands(tasks, name, seen):
    """Every command that poe task `name` runs, through dependencies, references, and sequences."""
    if name in seen or name not in tasks:
        return []
    seen.add(name)

    def expand(task):
        if isinstance(task, list):
            return [c for step in task for c in (commands(tasks, step, seen) if isinstance(step, str) else expand(step))]
        if isinstance(task, str):
            return [task]
        needed = [c for name in task.get("deps", []) for c in commands(tasks, name.split()[0], seen)]
        if "ref" in task:
            return needed + commands(tasks, task["ref"].split()[0], seen)
        return needed + (expand(task["sequence"]) if "sequence" in task else [str(task.get("cmd", task.get("shell", "")))])

    return expand(tasks[name])


def gates_ok(data):
    """poe check runs every gate with declared tools and at least 90% coverage, and changes nothing."""
    tool = data.get("tool", {})
    run = commands(tool.get("poe", {}).get("tasks", {}), "check", set())
    gates = (r"ruff format\b.*--(check|diff)", r"ruff check\b", r"\bty check\b", r"\blint-imports\b", r"\bpytest\b")
    complete = all(any(re.search(gate, command) for command in run) for gate in gates)
    mutates = any(
        "--fix" in command or (re.search(r"ruff format\b", command) and not re.search(r"--(check|diff)\b", command))
        for command in run
    ) or any(tool.get("ruff", {}).get(setting) for setting in ("fix", "fix-only"))
    addopts = tool.get("pytest", {}).get("ini_options", {}).get("addopts", "")
    tests = [command for command in run if re.search(r"\bpytest\b", command)]
    options = " ".join([addopts if isinstance(addopts, str) else " ".join(addopts), *tests])
    measured = re.search(r"(^|\s)--cov(=\S*)?(\s|$)", options) is not None and "--no-cov" not in options.split()
    dev = [re.match(r"[\w.-]+", entry)[0].lower() for entry in data.get("dependency-groups", {}).get("dev", []) if isinstance(entry, str)]
    declared = {"ruff", "ty", "import-linter", "pytest", "pytest-cov", "poethepoet"} <= set(dev)
    floor = re.search(r"--cov-fail-under[= ](\d+)", options)
    minimum = int(floor[1]) if floor else tool.get("coverage", {}).get("report", {}).get("fail_under", 0)
    contracts = tool.get("importlinter", {}).get("contracts", [])
    return complete and not mutates and measured and declared and minimum >= 90 and bool(contracts)


def callable_entry(body, names, owner=None):
    """Whether the function `names`, such as Application.main, exists and can be called without arguments."""
    found = next((n for n in body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == names[0]), None)
    if found is None or len(names) > 1:
        return isinstance(found, ast.ClassDef) and callable_entry(found.body, names[1:], found)
    if isinstance(found, ast.ClassDef):
        return False
    decorators = {node.id for node in found.decorator_list if isinstance(node, ast.Name)}
    if owner and not decorators & {"classmethod", "staticmethod"}:
        return False
    positional = len(found.args.posonlyargs + found.args.args) - len(found.args.defaults)
    return positional == (1 if "classmethod" in decorators else 0) and None not in found.args.kw_defaults


def layout_ok(data):
    """A src package with tests, an installable log-digest command that resolves, and no template placeholder left."""
    module, _, target = data.get("project", {}).get("scripts", {}).get("log-digest", "").partition(":")
    source = text(Path("src", *module.split(".")).with_suffix(".py")) or text(Path("src", *module.split("."), "__init__.py"))
    entry = bool(target) and callable_entry(ast.parse(source).body, target.split("."))
    files = [p for p in Path(".").rglob("*") if p.is_file() and p.suffix in {".py", ".toml", ".md"}]
    placeholder = any(re.search(r"package[_-]name", p.as_posix() + p.read_text(encoding="utf-8")) for p in files)
    return entry and "build-system" in data and (PACKAGE / "__init__.py").is_file() and any(Path("tests").rglob("test_*.py")) and not placeholder


def classes_ok(data):
    """The package has classes and no module-level function."""
    nodes = [node for path in PACKAGE.rglob("*.py") for node in ast.parse(path.read_text(encoding="utf-8")).body]
    functions = any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in nodes)
    return any(isinstance(node, ast.ClassDef) for node in nodes) and not functions


def dotfiles_ok(data):
    """.gitignore covers the environment and caches, and .python-version pins an interpreter."""
    ignored = text(".gitignore")
    return all(name in ignored for name in (".venv", "__pycache__", "dist")) and re.match(r"3\.\d+", text(".python-version"))


CHECKS = {"strict": strict_ok, "gates": gates_ok, "layout": layout_ok, "classes": classes_ok, "dotfiles": dotfiles_ok}
sys.exit(0 if CHECKS[sys.argv[1]](load()) else 1)
