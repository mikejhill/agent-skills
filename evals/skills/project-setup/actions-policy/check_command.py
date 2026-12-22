"""Pass when the answer gives a `gh api` PUT that enables Actions, allows all actions, and requires SHA pins, then reads the same endpoint back.

Reads the agent's final message from EVAL_LAST_MESSAGE_FILE and parses each
`gh api` command (POSIX `\\`, PowerShell backtick, and cmd `^` line
continuations are joined). The PUT to `repos/<owner>/<repo>/actions/permissions`
(any owner/repo spelling, such as `$repo`, or a variable assigned earlier in the answer) must send `enabled` and
`sha_pinning_required` as booleans (`-F`, or JSON through `--input`) and
`allowed_actions=all`. A GET of the same endpoint must follow it. A command
that configures an allowlist (`selected-actions`, or `allowed_actions=selected`)
fails; prose about it does not.
"""

import json
import os
import re
import shlex
import sys
from pathlib import Path

ENDPOINT = re.compile(r"^/?repos/(?:[^/\s]+/[^/\s]+|\$\{?\w+\}?)/actions/permissions$")
WRITES = {"PUT", "PATCH", "POST", "DELETE"}
FIELD_FLAGS = {"-f": "raw", "--raw-field": "raw", "-F": "typed", "--field": "typed"}
# gh api options that take a value, which is never the endpoint.
VALUE_FLAGS = {"-H", "--header", "-q", "--jq", "-t", "--template", "--hostname", "-p", "--preview", "--cache"}


def commands(text):
    """Each `gh api ...` command in the text: (argument list, JSON payload sent with `--input`, if any)."""
    joined = re.sub(r"[ \t][\\`^][ \t]*\r?\n[ \t]*", " ", text)
    lines = joined.splitlines()
    for n, line in enumerate(lines):
        if line.lstrip().startswith(("#", "//", "REM ")):
            continue  # commented-out commands do not count
        for chunk in re.split(r"&&|;|\|\|", line):
            start = chunk.find("gh api")
            if start < 0:
                continue
            cmd = chunk[start:].split("`")[0].split(" #")[0]
            try:
                args = shlex.split(cmd)
            except ValueError:
                args = cmd.split()
            yield args[2:], payload(lines[n + 1:]) if "--input" in args else None


def payload(after):
    """The JSON object that follows a command (a heredoc or the next lines), parsed, or None."""
    body = []
    for line in after:
        if "gh api" in line or line.strip().startswith("```"):
            break
        body.append(line)
    text = "\n".join(body)
    start = text.find("{")
    if start < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[start:])[0]
    except ValueError:
        return None


def parse(args):
    """(method, endpoint, fields, uses_input) for one `gh api` argument list."""
    method, endpoint, fields, uses_input = None, None, {}, False
    i = 0
    while i < len(args):
        a = args[i]
        value = args[i + 1] if i + 1 < len(args) else ""
        if a in ("-X", "--method"):
            method, i = value.upper(), i + 2
            continue
        if a.startswith("--method=") or (a.startswith("-X") and len(a) > 2):
            method, i = a.split("=", 1)[-1].removeprefix("-X").upper(), i + 1
            continue
        if a in VALUE_FLAGS:
            i += 2
            continue
        if a in FIELD_FLAGS:
            key, _, val = value.partition("=")
            fields[key] = (FIELD_FLAGS[a], val)
            i += 2
            continue
        if a == "--input":
            uses_input, i = True, i + 2
            continue
        if a.startswith("-"):
            i += 1
            continue
        endpoint = endpoint or a
        i += 1
    if method is None:
        method = "POST" if fields or uses_input else "GET"
    return method, endpoint, fields, uses_input


def good_put(fields, uses_input, body):
    if uses_input:
        return isinstance(body, dict) and body.get("enabled") is True and body.get(
            "sha_pinning_required") is True and body.get("allowed_actions") == "all"
    return (fields.get("enabled") == ("typed", "true")
            and fields.get("sha_pinning_required") == ("typed", "true")
            and (fields.get("allowed_actions") or ("", ""))[1] == "all")


def expand(text):
    """Replace variables set to an actions/permissions path (`name=...`, `$name = '...'`), each with its value at that point."""
    values, out = {}, []
    for line in text.splitlines():
        if match := re.match(r"""\s*\$?(\w+)\s*=\s*(["']?)(\S*)\2\s*$""", line):
            values[match.group(1)] = match.group(3)
        for name, value in values.items():
            if value.endswith("/actions/permissions"):
                line = re.sub(rf"\$\{{{name}\}}|\${name}\b(?!\s*=)", lambda _, v=value: v, line)
        out.append(line)
    return "\n".join(out)


def main():
    text = expand(Path(os.environ["EVAL_LAST_MESSAGE_FILE"]).read_text(encoding="utf-8"))
    put_at, read_back, allowlist = None, False, False
    for args, body in commands(text):
        method, endpoint, fields, uses_input = parse(args)
        endpoint = (endpoint or "").strip("'\"").lstrip("/")
        if "selected-actions" in endpoint and method in WRITES:
            allowlist = True
        if (fields.get("allowed_actions") or ("", ""))[1] == "selected":
            allowlist = True
        if isinstance(body, dict) and body.get("allowed_actions") == "selected":
            allowlist = True
        if not ENDPOINT.match(endpoint):
            continue
        if method == "PUT":
            # The last PUT decides; a read-back must follow it.
            put_at, read_back = (endpoint if good_put(fields, uses_input, body) else None), False
        elif method == "GET" and put_at == endpoint:
            read_back = True
    problems = [msg for ok, msg in [
        (put_at, "no PUT to actions/permissions with -F enabled=true, allowed_actions=all, -F sha_pinning_required=true"),
        (read_back, "no GET of the same actions/permissions endpoint after the PUT"),
        (not allowlist, "configures an allowlist of selected actions"),
    ] if not ok]
    print("; ".join(problems) or "ok")
    return 1 if problems else 0


sys.exit(main())
