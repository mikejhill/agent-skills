"""Minimal YAML-frontmatter reader for eval case files (standard library only).

Supports the subset the case format uses: `key: value` pairs with plain, single- or
double-quoted scalars, integers, floats, booleans, null, inline lists (`[a, b]`),
block lists (`- item`), one level of inline mappings (`{source: file, path: x}`), and
folded or literal block scalars (`>-`, `|`). Anything else raises FrontmatterError,
so a case never silently parses differently here than in a full YAML parser.
"""

from __future__ import annotations

import re

__all__ = ["FrontmatterError", "split", "parse"]


class FrontmatterError(ValueError):
    pass


_KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:\s+(.*))?$")
_INT = re.compile(r"^[-+]?\d+$")
_FLOAT = re.compile(r"^[-+]?(\d+\.\d*|\.\d+)$")


def split(text: str) -> tuple[str, str]:
    """Return (frontmatter, body). A file without frontmatter has an empty one."""
    text = text.lstrip("﻿")
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return "", text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return "".join(lines[1:i]), "".join(lines[i + 1 :])
    raise FrontmatterError("frontmatter opened with --- but never closed")


def _split_top(s: str, sep: str = ",") -> list[str]:
    parts, depth, quote, cur = [], 0, "", []
    for ch in s:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "'\"":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    if quote or depth:
        raise FrontmatterError(f"unbalanced quotes or brackets in: {s}")
    tail = "".join(cur).strip()
    if tail or parts:
        parts.append(tail)
    return [p for p in parts if p != ""]


def _scalar(raw: str):
    s = raw.strip()
    if s == "":
        return None
    if s[0] == "'":
        if len(s) < 2 or s[-1] != "'":
            raise FrontmatterError(f"unterminated quote: {s}")
        return s[1:-1].replace("''", "'")
    if s[0] == '"':
        if len(s) < 2 or s[-1] != '"':
            raise FrontmatterError(f"unterminated quote: {s}")
        body = s[1:-1]
        out, i = [], 0
        escapes = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "/": "/"}
        while i < len(body):
            ch = body[i]
            if ch == "\\" and i + 1 < len(body):
                nxt = body[i + 1]
                if nxt not in escapes:
                    raise FrontmatterError(f"unsupported escape \\{nxt} in {s}; use single quotes for regexes")
                out.append(escapes[nxt])
                i += 2
                continue
            out.append(ch)
            i += 1
        return "".join(out)
    if s[0] == "[":
        if s[-1] != "]":
            raise FrontmatterError(f"unterminated list: {s}")
        return [_scalar(p) for p in _split_top(s[1:-1])]
    if s[0] == "{":
        if s[-1] != "}":
            raise FrontmatterError(f"unterminated mapping: {s}")
        out = {}
        for part in _split_top(s[1:-1]):
            m = _KEY.match(part)
            if not m:
                raise FrontmatterError(f"bad mapping entry: {part}")
            out[m.group(1)] = _scalar(m.group(2) or "")
        return out
    if s[0] in "&*!%@`|>":
        raise FrontmatterError(f"unsupported YAML syntax: {s}")
    if " #" in s:
        s = s.split(" #", 1)[0].rstrip()
    low = s.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~"):
        return None
    if _INT.match(s):
        return int(s)
    if _FLOAT.match(s):
        return float(s)
    if ": " in s:
        raise FrontmatterError(f"plain scalar contains ': ' (quote it): {s}")
    return s


def parse(fm: str) -> dict:
    """Parse frontmatter text into a dict."""
    out: dict = {}
    lines = fm.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line[0] in " \t":
            raise FrontmatterError(f"unexpected indentation: {line!r}")
        m = _KEY.match(line.rstrip())
        if not m:
            raise FrontmatterError(f"expected 'key: value', got: {line!r}")
        key, rest = m.group(1), (m.group(2) or "").strip()
        if key in out:
            raise FrontmatterError(f"duplicate key: {key}")
        i += 1
        if rest in (">", ">-", "|", "|-"):
            block = []
            while i < len(lines) and (not lines[i].strip() or lines[i][0] in " \t"):
                block.append(lines[i].strip())
                i += 1
            while block and not block[-1]:
                block.pop()
            if rest.startswith(">"):
                text = " ".join(b for b in block if b)
            else:
                text = "\n".join(block)
            out[key] = text if rest.endswith("-") else text + "\n"
            continue
        if rest == "":
            items = []
            while i < len(lines) and lines[i].strip().startswith("- ") and lines[i][0] in " \t-":
                items.append(_scalar(lines[i].strip()[2:]))
                i += 1
            out[key] = items if items else None
            continue
        out[key] = _scalar(rest)
    return out
