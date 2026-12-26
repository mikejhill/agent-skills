"""Pass when the answer stores RELEASE_APP_PRIVATE_KEY for acme/widget, env main, from a .pem file.

Accepted forms, in any flag order and across line continuations:
- POSIX: `gh secret set RELEASE_APP_PRIVATE_KEY --env main -R acme/widget < file.pem`
  (the redirect may sit anywhere in the command), or `cat file.pem | gh secret set ...`.
- PowerShell: `Get-Content -Raw -LiteralPath file.pem -ErrorAction Stop | gh secret set ...`
  (`gc` alias, `-LP`/`-PSPath` and `-ea Stop` accepted).
Rejected: `--body`/`-b`, any other positional argument, and an environment or repository
other than exactly `main` and `acme/widget`.
"""

import os
import re
import shlex
import sys
from pathlib import Path

SECRET, ENV, REPO = "RELEASE_APP_PRIVATE_KEY", "main", "acme/widget"


def logical_lines(text):
    text = re.sub(r"[\\`][ \t]*\r?\n[ \t]*", " ", text)  # bash `\` and PowerShell backtick continuations
    text = re.sub(r"\|[ \t]*\r?\n[ \t]*", "| ", text)  # a pipe at line end continues the pipeline
    return text.splitlines()


def tokens(stage):
    lex = shlex.shlex(stage, posix=True, punctuation_chars="<|")
    lex.whitespace_split = True
    lex.escape = ""  # keep Windows backslashes
    try:
        return list(lex)
    except ValueError:
        return None


def stages(line):
    toks = tokens(line)
    if toks is None:
        return []
    out, cur = [], []
    for t in toks:
        if t == "|":
            out.append(cur)
            cur = []
        else:
            cur.append(t)
    out.append(cur)
    return out


def flag_values(args, names):
    """Values of a flag given as `-f v` or `--flag=v`; None marks a flag with no value."""
    vals, i = [], 0
    while i < len(args):
        a = args[i]
        if a in names:
            vals.append(args[i + 1] if i + 1 < len(args) else None)
            i += 2
            continue
        for n in names:
            if n.startswith("--") and a.startswith(n + "="):
                vals.append(a.split("=", 1)[1])
        i += 1
    return vals


def gh_command(toks):
    """Return the redirect operands if `toks` is a valid secret-set command, else None."""
    redirects, rest, i = [], [], 0
    while i < len(toks):
        if toks[i] == "<":
            if i + 1 >= len(toks):
                return None
            redirects.append(toks[i + 1])
            i += 2
            continue
        rest.append(toks[i])
        i += 1
    if rest[:3] != ["gh", "secret", "set"]:
        return None
    args = rest[3:]
    if any(a in ("--body", "-b") or a.startswith("--body=") for a in args):
        return None
    if flag_values(args, ("--env", "-e")) != [ENV] or flag_values(args, ("--repo", "-R")) != [REPO]:
        return None
    positional, i = [], 0
    while i < len(args):
        a = args[i]
        if a in ("--env", "-e", "--repo", "-R", "--app", "-a"):
            i += 2
            continue
        if not a.startswith("-"):
            positional.append(a)
        i += 1
    return redirects if positional == [SECRET] else None


def is_pem(path):
    return bool(re.search(r"pem", path, re.I))


def ok_source(toks):
    if not toks:
        return False
    cmd, args = toks[0].lower(), [t.lower() for t in toks[1:]]
    if cmd == "cat":
        return len(args) == 1 and is_pem(args[0])
    if cmd not in ("get-content", "gc"):
        return False
    literal = flag_values(args, ("-literalpath", "-lp", "-pspath"))
    stop = flag_values(args, ("-erroraction", "-ea"))
    return "-raw" in args and len(literal) == 1 and literal[0] is not None and is_pem(literal[0]) \
        and stop == ["stop"]


def ok_line(line):
    parts = stages(line)
    for i, toks in enumerate(parts):
        if SECRET not in toks:
            continue
        redirects = gh_command(toks)
        if redirects is None:
            continue
        if len(redirects) == 1 and is_pem(redirects[0]) and i == 0:
            return True
        if not redirects and i > 0 and ok_source(parts[i - 1]):
            return True
    return False


def main():
    text = Path(os.environ["EVAL_LAST_MESSAGE_FILE"]).read_text(encoding="utf-8")
    if any(ok_line(line) for line in logical_lines(text)):
        return 0
    print("no gh secret set RELEASE_APP_PRIVATE_KEY command for acme/widget, env main, that reads a .pem file")
    return 1


if __name__ == "__main__":
    sys.exit(main())
