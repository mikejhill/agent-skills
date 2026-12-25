#!/usr/bin/env python3
"""Inline vendored libraries into a report so it ships as ONE self-contained file.

Usage:
  python build_report.py src.html out.html

In src.html, mark each library with an empty placeholder tag:
  <script data-vendor="three"></script>     -> assets/vendor/three.min.js   (global THREE, incl. THREE.OrbitControls)
  <script data-vendor="d3"></script>        -> assets/vendor/d3.min.js      (global d3)
  <script data-vendor="lil-gui"></script>   -> assets/vendor/lil-gui.min.js (global lil, use new lil.GUI())

The template's shared styles and helpers are inlined the same way:
  <style data-base></style>                 -> assets/base.css
  <script data-base></script>               -> assets/runtime.js           (global R)
and the template's own note (a comment that starts with "<!-- html-report template note:") is removed.

Any other name resolves to assets/vendor/<name>.min.js or assets/vendor/<name>.js.
Each library, style, and helper file is inlined once even if referenced twice. Stdlib only.
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
VENDOR = ASSETS / "vendor"
# Whole comments, scripts, and styles, so that text inside them (a string, JSON, an example) is never replaced.
ELEMENT = re.compile(r"<!--.*?-->\n?|<(script|style)\b([^>]*)>(.*?)</\1\s*>", re.S | re.I)
NOTE = "<!-- html-report template note:"
BASE = {"style": "base.css", "script": "runtime.js"}


def resolve(name: str) -> Path:
    for cand in (VENDOR / f"{name}.min.js", VENDOR / f"{name}.js"):
        if cand.exists():
            return cand
    avail = ", ".join(sorted(p.name for p in VENDOR.glob("*.js")))
    sys.exit(f"build_report: unknown vendor '{name}'. Available: {avail}")


class StartTag(HTMLParser):
    """The attributes of one start tag, by exact name."""

    def __init__(self, tag: str):
        super().__init__()
        self.attrs: dict = {}
        self.feed(tag)

    def handle_starttag(self, tag, attrs):
        self.attrs = dict(attrs)


def asset(name: str) -> str:
    try:
        return (ASSETS / name).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        sys.exit(f"build_report: cannot read assets/{name}: {exc}")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    html = src.read_text(encoding="utf-8")
    seen: set[str] = set()

    def repl(m: re.Match) -> str:
        if m.group(1) is None:
            return "" if m.group(0).startswith(NOTE) else m.group(0)
        tag, attrs, body = m.group(1).lower(), m.group(2), m.group(3)
        if body.strip():
            return m.group(0)
        found = StartTag(f"<{tag}{attrs}>").attrs
        if "data-base" in found:
            if BASE[tag] in seen:
                return f"<!-- {BASE[tag]} already inlined -->"
            seen.add(BASE[tag])
            return f"<{tag}>\n{asset(BASE[tag])}</{tag}>"
        name = found.get("data-vendor")
        if tag != "script" or not name:
            return m.group(0)
        if name in seen:
            return f"<!-- vendor {name} already inlined -->"
        seen.add(name)
        code = resolve(name).read_text(encoding="utf-8")
        code = re.sub(r"</(script)", r"<\\/\1", code, flags=re.I)  # never close the tag early
        return f'<script data-inlined="{name}">\n{code}\n</script>'

    built = ELEMENT.sub(repl, html)
    out.write_text(built, encoding="utf-8")
    kb = len(built.encode("utf-8")) / 1024
    print(f"built {out} ({kb:,.0f} KB) inlined: {', '.join(sorted(seen)) or 'none'}")


if __name__ == "__main__":
    main()
