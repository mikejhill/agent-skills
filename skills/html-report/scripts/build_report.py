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
and a comment that starts with "<!-- template:" is removed.

Any other name resolves to assets/vendor/<name>.min.js or assets/vendor/<name>.js.
Each library is inlined once even if referenced twice. Stdlib only.
"""
import re
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
VENDOR = ASSETS / "vendor"
TAG = re.compile(r'<script\b[^>]*\bdata-vendor="([\w.-]+)"[^>]*>\s*</script>', re.I)
BASE_CSS = re.compile(r"<style\s+data-base\s*>\s*</style>", re.I)
BASE_JS = re.compile(r"<script\s+data-base\s*>\s*</script>", re.I)
NOTE = re.compile(r"<!-- template:.*?-->\n?", re.S)


def resolve(name: str) -> Path:
    for cand in (VENDOR / f"{name}.min.js", VENDOR / f"{name}.js"):
        if cand.exists():
            return cand
    avail = ", ".join(sorted(p.name for p in VENDOR.glob("*.js")))
    sys.exit(f"build_report: unknown vendor '{name}'. Available: {avail}")


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    html = src.read_text(encoding="utf-8")
    seen: set[str] = set()

    def repl(m: re.Match) -> str:
        name = m.group(1)
        if name in seen:
            return f"<!-- vendor {name} already inlined -->"
        seen.add(name)
        code = resolve(name).read_text(encoding="utf-8")
        code = re.sub(r"</(script)", r"<\\/\1", code, flags=re.I)  # never close the tag early
        return f'<script data-inlined="{name}">\n{code}\n</script>'

    css = (ASSETS / "base.css").read_text(encoding="utf-8")
    runtime = (ASSETS / "runtime.js").read_text(encoding="utf-8")
    html = NOTE.sub("", html)
    html = BASE_CSS.sub(lambda _: f"<style>\n{css}</style>", html)
    html = BASE_JS.sub(lambda _: f"<script>\n{runtime}</script>", html)
    built = TAG.sub(repl, html)
    out.write_text(built, encoding="utf-8")
    kb = len(built.encode("utf-8")) / 1024
    print(f"built {out} ({kb:,.0f} KB) inlined: {', '.join(sorted(seen)) or 'none'}")


if __name__ == "__main__":
    main()
