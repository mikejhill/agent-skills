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
REQUIRED = ("pyproject.toml", ".gitignore", ".python-version")
NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def collect(name: str) -> dict[str, str]:
    """Return the project's files as {destination path: text}."""
    package = name.replace("-", "_")
    if not NAME.fullmatch(name) or keyword.iskeyword(package):
        raise ValueError(f"invalid project name {name!r}; use lowercase words joined by hyphens, such as log-digest")
    files = {}
    for source in sorted(ASSETS.rglob("*")):
        relative = source.relative_to(ASSETS)
        # Tools run on the skill leave cache folders, such as .ruff_cache, among the assets
        if source.is_file() and not any(part.startswith((".", "__")) for part in relative.parts[:-1]):
            path = relative.as_posix().replace(PACKAGE, package)
            files[path] = source.read_text(encoding="utf-8").replace(PACKAGE, package).replace(PROJECT, name)
    for path in REQUIRED:
        if path not in files:
            raise ValueError(f"skill asset {path} is missing; reinstall the skill with its dotfiles")
    return files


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
