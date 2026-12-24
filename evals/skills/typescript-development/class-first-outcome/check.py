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
# The same without comments and string contents
CODE = re.sub(
    r"/\*.*?\*/|//[^\n]*|(\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)",
    lambda match: '""' if match.group(1) else " ",
    TEXT,
    flags=re.S,
)


def classes_ok():
    """At least one exported class is not an error type; `export { Name }` lists count."""
    declared = re.findall(
        r"^(export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+(\w+)(?![^{]*\bextends\s+\w*Error\b)", TEXT, flags=re.M
    )
    listed = set(re.findall(r"\w+", " ".join(re.findall(r"^export\s*\{([^}]*)\}", TEXT, flags=re.M))))
    return any(exported or name in listed for exported, name in declared)


def initializer(start):
    """Return the code after a declaration's `=`, skipping any type annotation (with its `=>`)."""
    match = re.compile(r"(?:=>|[^=;])*=(?![=>])\s*").match(CODE, start)
    return CODE[match.end() :] if match else ""


def skip_group(text, opening, closing):
    """Return text after its leading balanced group, or text itself when it has none."""
    if not text.startswith(opening):
        return text
    depth = 0
    for index, char in enumerate(text):
        if char == opening:
            depth += 1
        elif char == closing and text[index - 1] != "=":
            depth -= 1
            if depth == 0:
                return text[index + 1 :].lstrip()
    return text


def is_function(value):
    """Tell whether an initializer is a function or arrow function, generic or typed ones included."""
    value = re.sub(r"^async\b\s*", "", value)
    if re.match(r"function\b|\w+\s*=>", value):
        return True
    value = skip_group(value, "<", ">")
    if not value.startswith("("):
        return False
    rest = skip_group(value, "(", ")")
    # Collapse object types and bodies, so a return type reads as one word
    while (collapsed := re.sub(r"\{[^{}]*\}", "T", rest)) != rest:
        rest = collapsed
    return re.match(r"(?::[^=;]*)?=>", rest) is not None


def functions_ok():
    """No file declares a function, or a constant holding one, at the top level (column 0)."""
    if re.search(r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?function\b", CODE, flags=re.M):
        return False
    declarations = re.finditer(r"^(?:export\s+)?(?:const|let|var)\s+\w+", CODE, flags=re.M)
    return not any(is_function(initializer(match.end())) for match in declarations)


def headers_ok():
    """Every file has a purpose comment."""
    return all(re.search(r"/\*\*[^/]*@(?:file|fileoverview)\b", text[:600]) for text in SOURCES.values())


def errors_ok():
    """A specific Error subclass is thrown, directly or through a helper that builds it."""
    names = "|".join(re.findall(r"class\s+(\w+)\s+extends\s+\w*Error\b", TEXT))
    if not names:
        return False
    direct = re.search(rf"(?:\bthrow|\breject\()\s*new\s+(?:{names})\b", TEXT)
    built = re.search(rf"\bnew\s+(?:{names})\b", TEXT) and re.search(r"\bthrow\s+(?!new\b)[\w.#]+\s*\(", TEXT)
    return direct is not None or bool(built)


def has_parameter_property():
    """Tell whether a constructor parameter itself has a modifier; readonly inside its type is fine."""
    for match in re.finditer(r"\bconstructor\s*\(", CODE):
        depth, parameter = 0, ""
        for char in CODE[match.end() :]:
            if char in ",)" and depth == 0:
                if re.match(r"\s*(?:public|private|protected|readonly|override)\s+[\w{]", parameter):
                    return True
                if char == ")":
                    break
                parameter = ""
                continue
            depth += (char in "([{") - (char in ")]}")
            parameter += char
    return False


def output_ok():
    """No console output, any, or syntax that Node type stripping cannot run."""
    forbidden = (
        r"\bconsole\.",
        r"\bany\b",
        r"^(?:export\s+)?(?:declare\s+)?(?:const\s+)?enum\b",
        r"^(?:export\s+)?(?:namespace|module)\s+\w",
        r"^import\s+\w+\s*=",
    )
    return not has_parameter_property() and not any(re.search(pattern, CODE, flags=re.M) for pattern in forbidden)


CHECKS = {
    "classes": classes_ok,
    "functions": functions_ok,
    "headers": headers_ok,
    "errors": errors_ok,
    "output": output_ok,
}
sys.exit(0 if SOURCES and CHECKS[sys.argv[1]]() else 1)
