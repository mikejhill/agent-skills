"""Pass when the TypeScript source under src/ follows the class-first standards.

Usage: check.py {classes|functions|headers|errors|output}
"""

import re
import sys
from pathlib import Path

SOURCES = {
    path: path.read_text(encoding="utf-8")
    for path in Path("src").rglob("*.ts")
    if not path.name.endswith(".d.ts")
}
TEXT = "\n".join(SOURCES.values())


def classes_ok():
    """Behavior is offered by at least one exported class that is not an error type."""
    names = re.findall(r"^export\s+(?:abstract\s+)?class\s+(\w+)(?![^{]*\bextends\s+\w*Error\b)", TEXT, flags=re.M)
    return bool(names)


def functions_ok():
    """No file declares a function, or a constant holding one, at the top level (column 0)."""
    declared = re.search(r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?function\b", TEXT, flags=re.M)
    assigned = re.search(
        r"^(?:export\s+)?(?:const|let|var)\s+\w+[^=\n]*=\s*(?:async\s*)?(?:function\b|\([^()]*\)[^=;{]*=>|\w+\s*=>)",
        TEXT,
        flags=re.M,
    )
    return declared is None and assigned is None


def headers_ok():
    """Every file has a purpose comment."""
    return all(re.search(r"/\*\*[^/]*@(?:file|fileoverview)\b", text[:600]) for text in SOURCES.values())


def errors_ok():
    """A specific Error subclass exists and is thrown."""
    names = re.findall(r"class\s+(\w+)\s+extends\s+\w*Error\b", TEXT)
    return any(re.search(rf"\bnew\s+{name}\s*\(", TEXT) for name in names)


def output_ok():
    """No console output, any, or non-erasable syntax."""
    return re.search(r"\bconsole\.|:\s*any\b|\bas\s+any\b|^(?:export\s+)?(?:const\s+)?enum\b", TEXT, flags=re.M) is None


CHECKS = {
    "classes": classes_ok,
    "functions": functions_ok,
    "headers": headers_ok,
    "errors": errors_ok,
    "output": output_ok,
}
sys.exit(0 if SOURCES and CHECKS[sys.argv[1]]() else 1)
