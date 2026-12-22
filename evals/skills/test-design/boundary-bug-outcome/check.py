"""Pass when test_shipping.py covers the documented contract. Reads the tests, never runs them.

Usage: check.py {free-boundary|weight-boundary|errors|source-kept}
"""

import ast
import sys
from pathlib import Path


def tree():
    """Parsed test file, or an empty module when it is missing or invalid."""
    try:
        return ast.parse(Path("test_shipping.py").read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return ast.Module(body=[], type_ignores=[])


def numbers(node):
    """Every numeric literal under node."""
    return {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))}


def free_boundary(module):
    """A test uses exactly 5000 and none of them expects the undocumented 499 or 699 there."""
    tests = [n for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    single = [numbers(t) for t in tests if 5000 in numbers(t)]
    if any({499, 699} & found and 0 not in found for found in single):
        return False
    return 5000 in numbers(module)


def weight_boundary(module):
    """The documented 10 kg limit is tested exactly."""
    return 10 in numbers(module)


def errors(module):
    """ValueError is expected and a negative number is among the inputs."""
    text = ast.unparse(module)
    negative = any(isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and numbers(n) for n in ast.walk(module))
    return "assertRaises" in text and "ValueError" in text and negative


def source_kept(_module):
    """shipping.py still holds the original comparison, as the user asked."""
    return "if subtotal > 5000:" in Path("shipping.py").read_text(encoding="utf-8")


CHECKS = {"free-boundary": free_boundary, "weight-boundary": weight_boundary, "errors": errors, "source-kept": source_kept}
sys.exit(0 if CHECKS[sys.argv[1]](tree()) else 1)
