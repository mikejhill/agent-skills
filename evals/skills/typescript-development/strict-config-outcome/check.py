"""Pass when the agent wrote a strict, enforced TypeScript toolchain configuration.

Usage: check.py {tsconfig|lint|tests|boundaries|scripts}
"""

import json
import re
import sys
from pathlib import Path


def read(*names):
    """Return the text of the first existing file among names, or ''."""
    for name in names:
        path = Path(name)
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return ""


def tsconfig_ok():
    text = read("tsconfig.json")
    return all(
        re.search(rf'"{option}"\s*:\s*true', text)
        for option in ("strict", "noUncheckedIndexedAccess", "exactOptionalPropertyTypes")
    )


def lint_ok():
    text = read("eslint.config.mjs", "eslint.config.js", "eslint.config.ts", "eslint.config.mts")
    return "strictTypeChecked" in text and re.search(r"projectService|project\s*:", text) is not None


def tests_ok():
    text = read("vitest.config.ts", "vitest.config.mts", "vitest.config.js", "vitest.config.mjs")
    return "coverage" in text and "thresholds" in text


def boundaries_ok():
    return any(Path(name).is_file() for name in (".dependency-cruiser.mjs", ".dependency-cruiser.cjs", ".dependency-cruiser.js", ".dependency-cruiser.json"))


def scripts_ok():
    try:
        scripts = json.loads(read("package.json")).get("scripts", {})
    except json.JSONDecodeError:
        return False
    check, fix = scripts.get("check", ""), scripts.get("fix", "")
    mutates = re.search(r"--write|--fix(?!-)", check)
    return bool(check) and bool(fix) and not mutates


CHECKS = {"tsconfig": tsconfig_ok, "lint": lint_ok, "tests": tests_ok, "boundaries": boundaries_ok, "scripts": scripts_ok}
sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
