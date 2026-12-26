#!/usr/bin/env python3
"""Copy the skill's project files into a folder under the project's own name.

Only creates files. One that already exists with other content, or that a link
would place outside the folder, is left alone and listed under "kept".
Prints JSON: {"written": [...], "kept": [...]}.
Works on Windows, macOS, and Linux. Stdlib only, Python 3.10+.
"""

from __future__ import annotations

import argparse
import json
import keyword
import re
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "project"
PROJECT = "package-name"  # placeholders in the assets, also in file paths
PACKAGE = "package_name"
FILES = (
    "pyproject.toml", ".gitignore", ".python-version", "README.md",
    *(f"src/{PACKAGE}/{module}.py" for module in ("__init__", "__main__", "cli", "config", "core", "exceptions", "models")),
    "tests/conftest.py", "tests/test_cli.py", "tests/test_core.py",
)
# Standard modules of Python 3.12, the version the project pins, that other versions running this script lack
STANDARD_MODULES = sys.stdlib_module_names | frozenset(
    "aifc audioop cgi cgitb chunk crypt imghdr lib2to3 mailcap msilib nis nntplib ossaudiodev pipes sndhdr spwd sunau "
    "telnetlib tomllib uu xdrlib".split()
)
# Names that break the created project
RESERVED = frozenset(
    # Packages, modules, and commands that the development tools install
    "click coverage coverage3 grimp import-linter importlinter iniconfig lint-imports markdown-it markdown-it-py mdurl "
    "packaging pluggy poe poethepoet py pygmentize pygments pytest pytest-cov pytest-randomly pyyaml rich ruff ty yaml "
    # Commands of the virtual environment
    "activate deactivate pip python python3 "
    # Folders that ruff skips wherever they are, and the test package
    "buck-out dist node-modules site-packages tests venv "
    # Windows devices
    "aux con nul prn com1 com2 com3 com4 com5 com6 com7 com8 com9 lpt1 lpt2 lpt3 lpt4 lpt5 lpt6 lpt7 lpt8 lpt9".split()
)
NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def collect(name: str) -> dict[str, str]:
    """Return the project's files as {destination path: text}."""
    package = name.replace("-", "_")
    if not NAME.fullmatch(name) or keyword.iskeyword(package):
        raise ValueError(f"invalid project name {name!r}; use lowercase words joined by hyphens, such as log-digest")
    if package in STANDARD_MODULES:
        raise ValueError(f"project name {name!r} would hide Python's own {package!r} module; choose another name")
    if name in RESERVED:
        raise ValueError(f"project name {name!r} collides with a tool, a skipped folder, or a device; choose another name")
    for path in FILES:
        if not (ASSETS / path).is_file():
            raise ValueError(f"skill asset {path} is missing; reinstall the skill with its dotfiles")
    texts = {path: (ASSETS / path).read_text(encoding="utf-8") for path in FILES}
    return {
        path.replace(PACKAGE, package): text.replace(PACKAGE, package).replace(PROJECT, name) for path, text in texts.items()
    }


def blocked(folder: Path, destination: Path) -> bool:
    """Whether something other than a plain new file is at destination, or a link leads it out of folder."""
    return destination.is_symlink() or destination.exists() or not destination.resolve().is_relative_to(folder.resolve())


def create(folder: Path, name: str) -> dict[str, list[str]]:
    """Write the files that do not exist yet and report the rest."""
    written, kept = [], []
    for path, text in collect(name).items():
        destination = folder / path
        if blocked(folder, destination):
            same = destination.is_file() and destination.read_bytes().replace(b"\r\n", b"\n") == text.encode()
            if not same:
                kept.append(path)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        written.append(path)
    return {"written": written, "kept": kept}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Copy the Python project files into a folder. Only creates files.",
        epilog="example: python3 new_project.py ./log-digest --name log-digest",
    )
    parser.add_argument("folder", type=Path, help="project root; created if missing")
    parser.add_argument("--name", required=True, help="project and command name; the package gets underscores")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(create(args.folder, args.name), indent=1))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
