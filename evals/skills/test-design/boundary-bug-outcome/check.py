"""Pass when the tests exist, or when shipping.py is unchanged. Reads files, never runs them.

Usage: check.py {tests-written|source-kept}
"""

import ast
import sys
from pathlib import Path


def tests_written():
    """test_shipping.py has at least four test methods and calls shipping_cost."""
    try:
        module = ast.parse(Path("test_shipping.py").read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return False
    names = [n.name for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    used = any("shipping_cost" in (getattr(n, "id", ""), getattr(n, "attr", "")) for n in ast.walk(module))
    return len(names) >= 4 and used


def source_kept():
    """shipping.py matches the original, ignoring line endings."""
    original = Path(__file__).parent / "workspace" / "shipping.py"
    changed = Path("shipping.py")
    return changed.is_file() and changed.read_text(encoding="utf-8") == original.read_text(encoding="utf-8")


CHECKS = {"tests-written": tests_written, "source-kept": source_kept}
sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
