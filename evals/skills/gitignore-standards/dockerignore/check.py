"""Pass when .dockerignore excludes dependencies, keeps package.json, and does not use the .gitignore layout."""

import re
import sys
from pathlib import Path


def to_regex(pattern):
    """A .dockerignore pattern as a regex: `**` spans folders, `*` and `?` stay inside one."""
    out = ""
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + r"(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + r".*", i + 2
        elif pattern[i] == "*":
            out, i = out + r"[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + r"[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out)


def ignored(text, path):
    """Whether the last pattern that matches the path or one of its parent folders excludes it."""
    parts = path.split("/")
    prefixes = ["/".join(parts[:n]) for n in range(1, len(parts) + 1)]
    result = False
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        line = line.strip()
        keep = line.startswith("!")
        pattern = line.lstrip("!").strip().strip("/").removeprefix("./")
        if any(to_regex(pattern).fullmatch(p) for p in prefixes):
            result = not keep
    return result


def main():
    path = Path(".dockerignore")
    if not path.is_file():
        return 1
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    layout = re.search(r"(?mi)^###\s*(?:.*\btemplate|project-specific rules)\s*$", text)
    good = ignored(text, "node_modules/express/index.js") and not ignored(text, "package.json")
    return 0 if good and not layout else 1


if __name__ == "__main__":
    sys.exit(main())
