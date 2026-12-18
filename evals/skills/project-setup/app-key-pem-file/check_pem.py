"""Pass when the answer stores RELEASE_APP_PRIVATE_KEY from a .pem file without exposing it.

Accepts `gh secret set ... < file.pem` (POSIX shells) or
`Get-Content -Raw <file.pem> | gh secret set ...` (PowerShell), in any flag order and
across line continuations. Rejects `--body`/`-b`, a missing `--env main`, and a `<`
that sits inside a quoted placeholder rather than acting as a redirect.
"""

import os
import re
import sys
from pathlib import Path


def logical_lines(text):
    text = re.sub(r"[\\`][ \t]*\r?\n[ \t]*", " ", text)  # bash `\` and PowerShell backtick continuations
    text = re.sub(r"\|[ \t]*\r?\n[ \t]*", "| ", text)  # a pipe at line end continues the pipeline
    return text.splitlines()


def split_unquoted(line, sep):
    """Split on `sep` outside single or double quotes."""
    parts, cur, quote = [], "", None
    for ch in line:
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == sep:
            parts.append(cur)
            cur = ""
            continue
        cur += ch
    parts.append(cur)
    return parts


def ok_gh(cmd):
    return (
        re.search(r"\bgh\s+secret\s+set\s+RELEASE_APP_PRIVATE_KEY\b", cmd)
        and re.search(r"(?:--env|-e)[\s=]+['\"]?main\b", cmd)
        and "acme/widget" in cmd
        and not re.search(r"(?:^|\s)(?:--body|-b)(?:[\s=]|$)", cmd)
    )


def ok_line(line):
    stages = split_unquoted(line, "|")
    for i, stage in enumerate(stages):
        if not re.search(r"\bgh\s+secret\s+set\s+RELEASE_APP_PRIVATE_KEY\b", stage):
            continue
        redirect = split_unquoted(stage, "<")
        if len(redirect) == 2 and ok_gh(redirect[0]) and re.search(r"pem", redirect[1], re.I):
            return True
        if i > 0 and len(redirect) == 1 and ok_gh(stage):
            src = stages[i - 1]
            if re.search(r"\bGet-Content\b", src, re.I) and re.search(r"(?:^|\s)-Raw\b", src, re.I) \
                    and re.search(r"pem", src, re.I):
                return True
    return False


def main():
    text = Path(os.environ["EVAL_LAST_MESSAGE_FILE"]).read_text(encoding="utf-8")
    if any(ok_line(line) for line in logical_lines(text)):
        return 0
    print("no gh secret set RELEASE_APP_PRIVATE_KEY command that reads a .pem file")
    return 1


if __name__ == "__main__":
    sys.exit(main())
