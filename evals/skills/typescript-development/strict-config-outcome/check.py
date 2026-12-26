"""Pass when the agent wrote a strict, enforced TypeScript toolchain configuration.

Usage: check.py {tsconfig|lint|class-rules|tests|boundaries|scripts|dotfiles}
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


def eslint_config():
    return read("eslint.config.mjs", "eslint.config.js", "eslint.config.ts", "eslint.config.mts")


def class_rules_ok():
    """An enabled no-restricted-syntax rule has a selector that reaches top-level function declarations."""
    text = eslint_config()
    enabled = re.search(r"no-restricted-syntax[\"']\s*:\s*\[\s*(?:[\"']error[\"']|2)", text)
    # Quoted strings outside comments, except object keys such as jsdoc's "FunctionDeclaration": true
    tokens = re.finditer(r"/\*.*?\*/|//[^\n]*|([\"'`])((?:(?!\1).)*)\1(\s*:)?", text, flags=re.S)
    strings = [match[2] for match in tokens if match[1] and not match[3]]
    top_level = r"(?:^|,|\bProgram\s*>|\bExportNamedDeclaration\s*>|\$\{\w+\}\s*>|\)\s*>)\s*FunctionDeclaration\b"
    return enabled is not None and any(re.search(top_level, string) for string in strings)


def lint_ok():
    text = eslint_config()
    return "strictTypeChecked" in text and re.search(r"projectService|project\s*:", text) is not None


def tests_ok():
    """Vitest has coverage thresholds of at least 90 for all four metrics, and coverage is on when check runs the tests."""
    text = read("vitest.config.ts", "vitest.config.mts", "vitest.config.js", "vitest.config.mjs")
    floors = {key: re.search(rf"\b{key}\s*:\s*(\d+(?:\.\d+)?)", text) for key in ("lines", "branches", "functions", "statements")}
    hundred = re.search(r"\b100\s*:\s*true", text) is not None
    configured = "thresholds" in text and (
        hundred or all(match is not None and float(match.group(1)) >= 90 for match in floors.values())
    )
    coverage_block = re.search(r"coverage\s*:\s*\{(.*)", text, flags=re.S)
    always_on = (
        coverage_block is not None
        and re.match(r"(?:[^{}]|\{[^{}]*\})*?\benabled\s*:\s*true", coverage_block.group(1)) is not None
    )
    return configured and (always_on or "--coverage" in expand(load_scripts(), "check"))


def load_scripts():
    """Return package.json scripts, or {} when the file is missing or invalid."""
    try:
        return json.loads(read("package.json")).get("scripts", {})
    except json.JSONDecodeError:
        return {}


def expand(scripts, name, seen=None):
    """Return a script's command with every `pnpm/npm run <script>` reference inlined."""
    seen = seen if seen is not None else set()
    if name in seen or name not in scripts:
        return ""
    seen.add(name)
    command = scripts[name]

    def inline(match):
        name = match.group(1)
        if name not in scripts:
            return match.group(0)
        return "(" + expand(scripts, name, seen) + ")"

    return re.sub(r"\b(?:pnpm|npm|yarn)(?:\s+run)?\s+([\w:.-]+)", inline, command)


def boundaries_ok():
    """A dependency-cruiser config forbids something at error severity, and check runs it."""
    text = read(
        ".dependency-cruiser.mjs", ".dependency-cruiser.cjs", ".dependency-cruiser.js", ".dependency-cruiser.json"
    )
    has_rule = "forbidden" in text and re.search(r"severity[\"']?\s*:\s*[\"']error", text) is not None
    return has_rule and re.search(r"\bdepcruise\b|dependency-cruiser", expand(load_scripts(), "check")) is not None


def scripts_ok():
    """check runs every gate without writing; fix applies formatting and lint fixes."""
    scripts = load_scripts()
    check, fix = expand(scripts, "check"), expand(scripts, "fix")
    gates = (r"\btsc\b", r"\beslint\b", r"\bprettier\b[^&|;]*--check", r"\bvitest\b")
    runs_gates = all(re.search(gate, check) for gate in gates)
    mutates = re.search(r"--write\b|--fix\b|\s-w\b", check) is not None
    fixes = re.search(r"\bprettier\b[^&|;]*--write", fix) and re.search(r"\beslint\b[^&|;]*--fix", fix)
    return runs_gates and not mutates and bool(fixes)


def dotfiles_ok():
    """The Git, editor, and formatter dotfiles exist under their real names."""
    names = (".gitignore", ".gitattributes", ".editorconfig", ".prettierignore")
    return all(read(name).strip() for name in names)


CHECKS = {
    "tsconfig": tsconfig_ok,
    "lint": lint_ok,
    "class-rules": class_rules_ok,
    "tests": tests_ok,
    "boundaries": boundaries_ok,
    "scripts": scripts_ok,
    "dotfiles": dotfiles_ok,
}
sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
