#!/usr/bin/env python3
"""Check Terraform code for rules that terraform fmt, validate, and TFLint do not enforce.

Usage:
    python3 check_terraform.py [--shared DIR]... [--recursive] [--runtime R] [--json] [--list-rules] [DIR...]

Each DIR is one Terraform or OpenTofu module (its *.tf and *.tofu files, not subfolders). Terraform
reads only *.tf; OpenTofu also reads *.tofu, where x.tofu replaces x.tf. By default both file
sets are checked; --runtime picks one. With --recursive, every folder under each DIR that holds such
files is checked as its own module (.terraform/ and hidden folders are skipped). Folders given with --shared are shared modules (libraries) and
also get the shared-module rules. The current folder is checked when no folder is given.

Suppress one finding with a comment directly above the block or attribute it reports:
    # tfcheck:ignore=<rule>[,<rule>] <reason>
A suppression without a reason is itself reported.

Prints findings as "path:line: rule: message" (JSON with --json). Exits 1 when any finding
is reported, 2 on bad usage. Stdlib only, Python 3.9+, any OS. Reads files, never writes.
Only native syntax is read; *.tf.json, hidden, and override files (override.tf, *_override.tf)
are skipped.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

RULES = {
    "redundant-depends-on": "depends_on entry the block already depends on through references",
    "unexplained-depends-on": "depends_on without a comment saying which hidden dependency it encodes",
    "module-depends-on": "depends_on on a module call (defers every data source in the module)",
    "type-in-name": "block name repeats its type: resource/data type words, module in a module name, a _var or _output suffix",
    "count-over-collection": "count derived from length(); use for_each over a map or set, or a bool",
    "bad-suppression": "tfcheck:ignore comment without a known rule and a reason",
    "create-variable": "shared module lacks variable \"create\" (type bool, default true)",
    "create-gate": "shared module block whose count/for_each does not depend on var.create",
    "create-flag-unused": "create_* variable that is not bool or gates no count/for_each",
    "provider-in-module": "provider block in a shared module (callers pass providers)",
    "backend-in-module": "backend or cloud block in a shared module",
    "module-readme": "shared module without README.md holding the terraform-docs markers",
    "create-secondary-toggle": "two resources of one type gated only by var.create (secondary lacks create_*)",
}
SHARED_RULES = {"create-variable", "create-gate", "create-flag-unused", "provider-in-module", "backend-in-module",
                "module-readme", "create-secondary-toggle"}

IDENT = r"[A-Za-z_][A-Za-z0-9_-]*"
REF = re.compile(
    rf"(?<![\w.])(?:(data|ephemeral)\.({IDENT})\.({IDENT})|(module)\.({IDENT})|(local)\.({IDENT})|(var)\.({IDENT})"
    rf"|([a-z][a-z0-9]*_[A-Za-z0-9_-]*)\.({IDENT}))"
)
HEADER = re.compile(rf"({IDENT})((?:[ \t]*\"[^\"\n]*\"|[ \t]+{IDENT})*)[ \t]*\{{")
LABEL = re.compile(r"\"([^\"\n]*)\"|([A-Za-z_][\w-]*)")
ATTR = re.compile(rf"[ \t]*({IDENT})[ \t]*=(?![=>])")
SUPPRESS = re.compile(r"tfcheck:ignore=([\w,-]*)(.*)")
HEREDOC = re.compile(r"<<(-?)([A-Za-z_][\w-]*)[ \t]*\n")
GATED_KINDS = {"resource", "data", "module", "ephemeral"}


@dataclass
class Source:
    """One .tf file: its text, a masked copy for parsing, and its comments by line."""

    path: Path
    text: str
    masked: str = ""
    comments: dict[int, str] = field(default_factory=dict)
    line_starts: list[int] = field(default_factory=list)

    def line(self, pos: int) -> int:
        lo, hi = 0, len(self.line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.line_starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1


@dataclass
class Attr:
    name: str
    start: int
    end: int
    line: int
    end_line: int


@dataclass
class Block:
    kind: str
    labels: list[str]
    src: Source
    start: int
    body_start: int
    body_end: int
    line: int
    attrs: dict[str, Attr] = field(default_factory=dict)
    nested: list[tuple[str, int, int]] = field(default_factory=list)

    @property
    def body(self) -> str:
        return self.src.masked[self.body_start:self.body_end]

    def value(self, name: str) -> str:
        a = self.attrs.get(name)
        return self.src.masked[a.start:a.end] if a else ""

    def raw_value(self, name: str) -> str:
        a = self.attrs.get(name)
        return self.src.text[a.start:a.end] if a else ""


@dataclass
class Finding:
    path: str
    line: int
    rule: str
    message: str


# ---------------------------------------------------------------- lexing


def mask(src: Source) -> None:
    """Blank comments and literal string text; keep code, quotes, interpolations, and newlines."""
    text = src.text
    out = list(text)
    n = len(text)
    i = 0
    # stack entries: ("code", depth) or ("str",) or ("heredoc", marker)
    stack: list[tuple] = [("code", 0)]

    def blank(a: int, b: int) -> None:
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        top = stack[-1]
        c = text[i]
        if top[0] == "code":
            if c == "#" or text.startswith("//", i):
                j = text.find("\n", i)
                j = n if j < 0 else j
                src.comments.setdefault(text.count("\n", 0, i) + 1, text[i:j])
                blank(i, j)
                i = j
                continue
            if text.startswith("/*", i):
                j = text.find("*/", i + 2)
                j = n if j < 0 else j + 2
                line = text.count("\n", 0, i) + 1
                for k, part in enumerate(text[i:j].split("\n")):
                    src.comments.setdefault(line + k, part)
                blank(i, j)
                i = j
                continue
            if c == '"':
                stack.append(("str",))
                i += 1
                continue
            m = HEREDOC.match(text, i)
            if m:
                stack.append(("heredoc", m.group(2)))
                i = m.end()
                continue
            if c == "{":
                stack[-1] = ("code", top[1] + 1)
            elif c == "}":
                if top[1] == 0 and len(stack) > 1:
                    stack.pop()  # end of ${ } or %{ }
                    i += 1
                    continue
                stack[-1] = ("code", top[1] - 1)
            i += 1
            continue
        if top[0] == "str":
            if c == "\\":
                blank(i, min(i + 2, n))
                i += 2
                continue
            if c == '"':
                stack.pop()
                i += 1
                continue
            if c == "\n":  # unterminated string: recover at end of line
                stack.pop()
                i += 1
                continue
            if text.startswith(("$${", "%%{"), i):
                blank(i, i + 3)
                i += 3
                continue
            if text.startswith(("${", "%{"), i):
                stack.append(("code", 0))
                i += 2
                continue
            blank(i, i + 1)
            i += 1
            continue
        # heredoc: literal lines until a line holding only the marker
        line_end = text.find("\n", i)
        line_end = n if line_end < 0 else line_end
        if text[i:line_end].strip() == top[1] and (i == 0 or text[i - 1] == "\n"):
            stack.pop()
            i = line_end
            continue
        if text.startswith(("$${", "%%{"), i):
            blank(i, i + 3)
            i += 3
            continue
        if text.startswith(("${", "%{"), i):
            stack.append(("code", 0))
            i += 2
            continue
        if c != "\n":
            out[i] = " "
        i += 1
    src.masked = "".join(out)
    src.line_starts = [0] + [m.end() for m in re.finditer("\n", text)]


def match_brace(masked: str, open_pos: int) -> int:
    """Return the index of the brace closing the one at open_pos (or len on EOF)."""
    depth = 0
    for k in range(open_pos, len(masked)):
        ch = masked[k]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return k
    return len(masked)


def split_body(block: Block) -> None:
    """Find top-level attributes and nested blocks inside a block body."""
    m = block.src.masked
    i, end = block.body_start, block.body_end
    depth = 0
    starts: list[tuple[str, int, int]] = []  # name, value start, attr line pos
    at_line_start = True
    while i < end:
        ch = m[i]
        if at_line_start and depth == 0:
            am = ATTR.match(m, i, end)
            if am:
                starts.append((am.group(1), am.end(), i))
                i = am.end()
                at_line_start = False
                continue
            hm = HEADER.match(m, i + len(m[i:end]) - len(m[i:end].lstrip(" \t")), end)
            if hm:
                close = match_brace(m, hm.end() - 1)
                block.nested.append((hm.group(1), hm.end(), close))
                starts.append(("", close, hm.start()))  # the header ends the previous attribute
                i = close + 1
                at_line_start = False
                continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        at_line_start = ch == "\n"
        i += 1
    for k, (name, vstart, apos) in enumerate(starts):
        if not name:
            continue
        vend = starts[k + 1][2] if k + 1 < len(starts) else end
        expr_end = vstart + len(m[vstart:vend].rstrip())  # comments are blanked, so this ends the expression
        block.attrs[name] = Attr(name, vstart, vend, block.src.line(apos),
                                 block.src.line(max(vstart, expr_end - 1)))


def parse(path: Path) -> list[Block]:
    src = Source(path, path.read_text(encoding="utf-8-sig"))
    mask(src)
    m = src.masked
    blocks: list[Block] = []
    i = 0
    while i < len(m):
        ws = len(m) - len(m[i:].lstrip())
        i = ws
        if i >= len(m):
            break
        hm = HEADER.match(m, i)
        if not hm:
            nl = m.find("\n", i)
            i = len(m) if nl < 0 else nl + 1
            continue
        labels = [lm.group(1) if lm.group(1) is not None else lm.group(2)
                  for lm in LABEL.finditer(src.text[hm.start(2):hm.end(2)])]
        close = match_brace(m, hm.end() - 1)
        b = Block(hm.group(1), labels, src, hm.start(), hm.end(), close, src.line(hm.start()))
        split_body(b)
        blocks.append(b)
        i = close + 1
    return blocks


# ---------------------------------------------------------------- expressions

EMPTY = {"0", "false", "{}", "[]", "toset([])", "tomap({})", "tolist([])"}


def split_top(expr: str, sep: str) -> list[str]:
    """Split on sep outside brackets. For "?" the split is at the first top-level ?; for ":"
    at the colon matching it (nested ternaries in the true branch are skipped)."""
    parts, depth, start, k, pending = [], 0, 0, 0, 0
    while k < len(expr):
        ch = expr[k]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0 and sep == ":" and ch == "?":
            pending += 1
        elif depth == 0 and expr.startswith(sep, k):
            if sep == ":" and pending:
                pending -= 1
            else:
                parts.append(expr[start:k])
                start = k + len(sep)
                k = start
                if sep in ("?", ":"):
                    parts.append(expr[start:])
                    return parts
                continue
        k += 1
    parts.append(expr[start:])
    return parts


def strip_parens(e: str) -> str:
    while e.startswith("(") and e.endswith(")"):
        depth = 0
        for k, ch in enumerate(e):
            depth += ch in "([{"
            depth -= ch in ")]}"
            if depth == 0 and k < len(e) - 1:
                return e
        e = e[1:-1].strip()
    return e


# ---------------------------------------------------------------- model


def node_id(b: Block) -> str | None:
    if b.kind == "resource" and len(b.labels) == 2:
        return f"{b.labels[0]}.{b.labels[1]}"
    if b.kind in ("data", "ephemeral") and len(b.labels) == 2:
        return f"{b.kind}.{b.labels[0]}.{b.labels[1]}"
    if b.kind in ("module", "output", "variable") and len(b.labels) == 1:
        return f"{b.kind}.{b.labels[0]}"
    return None


BOUND = re.compile(rf"\bfor\s+({IDENT})(?:\s*,\s*({IDENT}))?\s+in\b|\biterator\s*=\s*({IDENT})|\bdynamic\s+\"({IDENT})\"")


def refs(text: str) -> set[str]:
    """References in masked text, minus names bound by for expressions and dynamic blocks."""
    bound = {n for m in BOUND.finditer(text) for n in m.groups() if n}
    found = set()
    for m in REF.finditer(text):
        if (m.group(1) or m.group(4) or m.group(6) or m.group(8) or m.group(10)) in bound:
            continue  # a for-expression or iterator name shadows this reference
        if m.group(1):
            found.add(f"{m.group(1)}.{m.group(2)}.{m.group(3)}")
        elif m.group(4):
            found.add(f"module.{m.group(5)}")
        elif m.group(6):
            found.add(f"local.{m.group(7)}")
        elif m.group(8):
            found.add(f"variable.{m.group(9)}")
        else:
            found.add(f"{m.group(10)}.{m.group(11)}")
    return found


@dataclass
class Module:
    path: Path
    blocks: list[Block]
    nodes: dict[str, Block | Attr] = field(default_factory=dict)
    edges: dict[str, set[str]] = field(default_factory=dict)
    local_text: dict[str, str] = field(default_factory=dict)

    def build(self) -> None:
        for b in self.blocks:
            if b.kind == "locals":
                for name, a in b.attrs.items():
                    nid = f"local.{name}"
                    self.nodes[nid] = a
                    self.local_text[nid] = b.src.masked[a.start:a.end]
                    self.edges[nid] = refs(self.local_text[nid])
                continue
            nid = node_id(b)
            if nid:
                self.nodes[nid] = b
                self.edges[nid] = refs(b.body)
        for nid in self.edges:
            self.edges[nid] = {r for r in self.edges[nid] if r in self.nodes and r != nid}

    def full_module_edge(self, cur: str, mod: str, origin: str) -> bool:
        """A module output reference waits only for that output; depends_on waits for the whole module."""
        node = self.nodes.get(cur)
        return cur != origin and isinstance(node, Block) and any(
            r == mod for r in refs(node.value("depends_on")))

    def closure(self, text: str) -> set[str]:
        """References in text, expanding locals transitively."""
        out: set[str] = set()
        todo = list(refs(text))
        while todo:
            r = todo.pop()
            if r not in out:
                out.add(r)
                todo.extend(refs(self.local_text.get(r, "")))
        return out

    def off_when_disabled(self, expr: str, switch: str = "create", seen: frozenset = frozenset()) -> bool:
        """True when expr is false, 0, or empty whenever var.<switch> is false.

        Understands parentheses, &&, ||, ternaries with an empty false branch, and locals.
        Anything else (functions, negation, for expressions) is treated as not gated.
        """
        e = strip_parens(expr.strip())
        q = split_top(e, "?")
        if len(q) == 2:
            branches = split_top(q[1], ":")
            if len(branches) != 2:
                return False
            when_false = strip_parens(branches[1].strip()).replace(" ", "")
            return (self.off_when_disabled(q[0], switch, seen) and when_false in EMPTY) or (
                self.off_when_disabled(branches[0], switch, seen) and self.off_when_disabled(branches[1], switch, seen))
        parts = split_top(e, "||")
        if len(parts) > 1:
            return all(self.off_when_disabled(p, switch, seen) for p in parts)
        parts = split_top(e, "&&")
        if len(parts) > 1:
            return any(self.off_when_disabled(p, switch, seen) for p in parts)
        if e == f"var.{switch}":
            return True
        m = re.fullmatch(rf"local\.({IDENT})", e)
        if m and f"local.{m.group(1)}" in self.local_text and m.group(1) not in seen:
            return self.off_when_disabled(self.local_text[f"local.{m.group(1)}"], switch, seen | {m.group(1)})
        return False

# ---------------------------------------------------------------- checks


def type_words(kind: str, labels: list[str]) -> set[str]:
    if kind in ("resource", "data", "ephemeral") and labels:
        parts = labels[0].lower().split("_")
        return {p for p in parts[1:] if p} if len(parts) > 1 else set()
    return {"module": {"module", "mod"}}.get(kind, set())


KIND_SUFFIXES = {"variable": ("_var", "_variable"), "output": ("_output", "_out")}


def singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


class Checker:
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def report(self, block: Block, line: int, rule: str, message: str, anchor_lines: list[int]) -> None:
        for anchor in anchor_lines:
            for k in self.comment_run_above(block.src, anchor) + [anchor]:
                sm = SUPPRESS.search(block.src.comments.get(k, ""))
                if sm and rule in sm.group(1).split(","):
                    return
        self.findings.append(Finding(str(block.src.path), line, rule, message))

    @staticmethod
    def comment_run_above(src: Source, line: int) -> list[int]:
        out = []
        k = line - 1
        while k >= 1 and k in src.comments and not src.masked.split("\n")[k - 1].strip():
            out.append(k)
            k -= 1
        return out

    def check_suppressions(self, sources: list[Source]) -> None:
        for src in sources:
            for line, text in sorted(src.comments.items()):
                sm = SUPPRESS.search(text)
                if not sm:
                    continue
                names = [r for r in sm.group(1).split(",") if r]
                bad = [r for r in names if r not in RULES]
                if not names or bad or not sm.group(2).strip():
                    why = f"unknown rule {', '.join(bad)}" if bad else "needs a rule and a reason"
                    self.findings.append(Finding(str(src.path), line, "bad-suppression", why))

    def check_module(self, mod: Module, shared: bool) -> None:
        mod.build()
        for b in mod.blocks:
            nid = node_id(b)
            self.check_name(b)
            if b.kind in GATED_KINDS and "length(" in b.value("count").replace(" ", ""):
                a = b.attrs["count"]
                self.report(b, a.line, "count-over-collection",
                            "count uses length(); use for_each over a map or set, or a bool toggle",
                            [b.line, a.line])
            if "depends_on" in b.attrs and nid:
                self.check_depends_on(mod, b, nid)
        if shared:
            self.check_shared(mod)

    def check_name(self, b: Block) -> None:
        if not b.labels:
            return
        name = b.labels[-1]
        words = type_words(b.kind, b.labels)
        hit = sorted({w for w in name.lower().split("_") if singular(w) in {singular(t) for t in words}})
        hit += [s.lstrip("_") for s in KIND_SUFFIXES.get(b.kind, ()) if name.lower().endswith(s)]
        if hit:
            what = f'type "{b.labels[0]}"' if b.kind in ("resource", "data", "ephemeral") else f"block kind {b.kind}"
            self.report(b, b.line, "type-in-name",
                        f'name "{name}" repeats {", ".join(hit)} from its {what}; '
                        'name it for its role, or "this" when it is the only one', [b.line])

    def check_depends_on(self, mod: Module, b: Block, nid: str) -> None:
        a = b.attrs["depends_on"]
        anchors = [b.line, a.line]
        if b.kind == "module":
            self.report(b, a.line, "module-depends-on",
                        "depends_on on a module call defers its data sources and widens every plan; "
                        "pass the dependency in as an input instead", anchors)
        explained = any(k in b.src.comments for k in range(a.line, a.end_line + 1)) or bool(
            self.comment_run_above(b.src, a.line))
        if not explained:
            self.report(b, a.line, "unexplained-depends-on",
                        "add a comment naming the hidden dependency this depends_on encodes", anchors)
        for target in sorted(refs(b.value("depends_on"))):
            if target not in mod.nodes:
                continue
            if self.reached_without(mod, b, nid, target):
                self.report(b, a.line, "redundant-depends-on",
                            f"{target} is already a dependency through references; remove it from depends_on",
                            anchors)

    @staticmethod
    def reached_without(mod: Module, b: Block, nid: str, target: str) -> bool:
        """Re-run reachability with this block's depends_on removed from its edges."""
        a = b.attrs["depends_on"]
        body = b.src.masked[b.body_start:a.start] + b.src.masked[a.end:b.body_end]
        saved = mod.edges[nid]
        mod.edges[nid] = {r for r in refs(body) if r in mod.nodes and r != nid}
        try:
            seen: set[str] = set()
            todo = [nid]
            while todo:
                cur = todo.pop()
                for nxt in mod.edges.get(cur, ()):
                    if nxt == target and (not target.startswith("module.") or mod.full_module_edge(cur, nxt, nid)):
                        return True
                    if nxt in seen or nxt.startswith("module."):
                        continue
                    seen.add(nxt)
                    todo.append(nxt)
            return False
        finally:
            mod.edges[nid] = saved

    def check_shared(self, mod: Module) -> None:
        readme = mod.path / "README.md"
        text = readme.read_text(encoding="utf-8", errors="replace") if readme.is_file() else ""
        if "<!-- BEGIN_TF_DOCS -->" not in text or "<!-- END_TF_DOCS -->" not in text:
            self.findings.append(Finding(str(readme), 0, "module-readme",
                                         "add README.md with <!-- BEGIN_TF_DOCS --> and <!-- END_TF_DOCS --> markers "
                                         "so terraform-docs keeps the inputs and outputs current"))
        create = mod.nodes.get("variable.create")
        first = mod.blocks[0] if mod.blocks else None
        if not isinstance(create, Block):
            if first:
                self.findings.append(Finding(str(mod.path), 0, "create-variable",
                                             'add variable "create" (type = bool, default = true, nullable = false)'))
        else:
            typ = create.value("type").strip()
            default = create.value("default").strip()
            nullable = create.value("nullable").strip()
            if typ != "bool" or default != "true" or nullable != "false":
                self.report(create, create.line, "create-variable",
                            'variable "create" needs type = bool, default = true, and nullable = false',
                            [create.line])
        gate_exprs: list[str] = []
        for b in mod.blocks:
            if b.kind in ("provider",):
                self.report(b, b.line, "provider-in-module",
                            "remove the provider block; declare configuration_aliases and let callers pass providers",
                            [b.line])
            if b.kind == "terraform":
                for kind, start, _ in b.nested:
                    if kind in ("backend", "cloud"):
                        line = b.src.line(start)
                        self.report(b, line, "backend-in-module",
                                    f"remove the {kind} block; state belongs to root configurations", [b.line, line])
            if b.kind not in GATED_KINDS:
                continue
            gates = [b.value("count"), b.value("for_each")]
            if b.kind == "module":
                gates.append(b.value("create"))  # a submodule's own create switch also gates it
            gate_exprs += [e for e in gates if e.strip()]
            if not any(e.strip() and mod.off_when_disabled(e) for e in gates):
                self.report(b, b.line, "create-gate",
                            f'{b.kind} "{".".join(b.labels)}" must create nothing when var.create is false '
                            "(count = local.create && ... ? 1 : 0, or for_each = local.create ? x : {})", [b.line])
        self.check_secondary_toggles(mod)
        for nid, node in mod.nodes.items():
            if not nid.startswith("variable.create_") or not isinstance(node, Block):
                continue
            if node.value("type").strip() != "bool":
                self.report(node, node.line, "create-flag-unused",
                            f"{nid[9:]} must be type = bool; use another prefix for other settings", [node.line])
            elif not any(mod.off_when_disabled(e, nid[len("variable."):]) for e in gate_exprs):
                self.report(node, node.line, "create-flag-unused",
                            f"{nid[9:]} turns off no count, for_each, or child create input; "
                            "gate the resources it names or rename it",
                            [node.line])


    def check_secondary_toggles(self, mod: Module) -> None:
        """Heuristic: two resources of one type that only var.create gates means a secondary
        resource (a dead-letter queue, a replica bucket) has no create_* toggle of its own."""
        seen: dict[str, Block] = {}
        for b in mod.blocks:
            if b.kind != "resource" or len(b.labels) != 2:
                continue
            gate = b.value("count") + " " + b.value("for_each")
            variables = {r for r in mod.closure(gate) if r.startswith("variable.")}
            if variables != {"variable.create"}:
                continue
            first = seen.setdefault(b.labels[0], b)
            if first is not b:
                self.report(b, b.line, "create-secondary-toggle",
                            f"{b.labels[0]}.{b.labels[1]} and {b.labels[0]}.{first.labels[1]} are both gated only "
                            "by var.create; give the secondary one its own create_* variable", [b.line])


# ---------------------------------------------------------------- driver


def module_dirs(root: Path, recursive: bool) -> list[Path]:
    if not recursive:
        return [root]
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        if any(f.endswith((".tf", ".tofu")) for f in filenames):
            out.append(Path(dirpath))
    return out


def is_override(f: Path) -> bool:
    return f.stem == "override" or f.stem.endswith("_override")


def config_sets(path: Path, runtime: str) -> list[list[Path]]:
    """The file sets each runtime reads: Terraform reads *.tf only; OpenTofu reads *.tf and
    *.tofu, and x.tofu replaces x.tf. "both" checks each distinct set."""
    def load(suffix: str) -> list[Path]:
        return sorted(f for f in path.glob(f"*{suffix}") if not f.name.startswith(".") and not is_override(f))

    tf = load(".tf")
    tofu_files = load(".tofu")
    stems = {f.stem for f in tofu_files}
    sets = {"terraform": [tf], "opentofu": [sorted([f for f in tf if f.stem not in stems] + tofu_files)]}
    chosen = sets["terraform"] + sets["opentofu"] if runtime == "both" else sets[runtime]
    return [list(x) for x in dict.fromkeys(tuple(x) for x in chosen) if x]


def run(dirs: list[Path], shared: list[Path], recursive: bool, runtime: str = "both") -> list[Finding]:
    checker = Checker()
    sources: dict[str, Source] = {}
    targets: list[tuple[Path, bool]] = []
    shared_set = {p.resolve() for p in shared}
    for d in dirs:
        targets += [(p, p.resolve() in shared_set) for p in module_dirs(d, recursive)]
    targets += [(p, True) for p in shared if p.resolve() not in {t.resolve() for t, _ in targets}]
    for path, is_shared in targets:
        for files in config_sets(path, runtime):
            blocks: list[Block] = []
            for f in files:
                parsed = parse(f)
                blocks += parsed
                if parsed:
                    sources[str(f)] = parsed[0].src
            if blocks:
                checker.check_module(Module(path, blocks), is_shared)
    checker.check_suppressions(list(sources.values()))
    unique = {(f.path, f.line, f.rule, f.message): f for f in checker.findings}
    return sorted(unique.values(), key=lambda f: (f.path, f.line, f.rule))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dirs", nargs="*", type=Path, help="module folders (default: current folder)")
    ap.add_argument("--shared", action="append", type=Path, default=[], help="shared module folder (repeatable)")
    ap.add_argument("--recursive", action="store_true", help="check every folder with *.tf files under each DIR")
    ap.add_argument("--runtime", choices=("both", "terraform", "opentofu"), default="both",
                    help="whose file selection to check when *.tofu files exist (default: both)")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    ap.add_argument("--list-rules", action="store_true", help="print the rules and exit")
    args = ap.parse_args(argv)
    if args.list_rules:
        for name, text in RULES.items():
            sys.stdout.write(f"{name}{' (shared)' if name in SHARED_RULES else ''}: {text}\n")
        return 0
    dirs = args.dirs or ([] if args.shared else [Path(".")])
    for d in dirs + args.shared:
        if not d.is_dir():
            sys.stderr.write(f"not a folder: {d}\n")
            return 2
    findings = run(dirs, args.shared, args.recursive, args.runtime)
    if args.json:
        sys.stdout.write(json.dumps([f.__dict__ for f in findings], indent=2) + "\n")
    else:
        for f in findings:
            sys.stdout.write(f"{f.path}:{f.line}: {f.rule}: {f.message}\n")
        sys.stderr.write(f"{len(findings)} finding(s)\n")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
