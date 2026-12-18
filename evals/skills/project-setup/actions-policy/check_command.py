"""Pass when the answer gives a `gh api` PUT that enables Actions, allows all actions, and requires SHA pins, then reads the same endpoint back.

Reads the agent's final message from EVAL_LAST_MESSAGE_FILE and parses each
`gh api` command (POSIX `\\`, PowerShell backtick, and cmd `^` line
continuations are joined). The PUT to `repos/<owner>/<repo>/actions/permissions`
(any owner/repo spelling, such as `$repo`) must send `enabled` and
`sha_pinning_required` as booleans (`-F`, or JSON through `--input`) and
`allowed_actions=all`. A GET of the same endpoint must follow it. A command
that configures an allowlist (`selected-actions`, or `allowed_actions=selected`)
fails; prose about it does not.
"""

import os
import re
import shlex
import sys
from pathlib import Path

ENDPOINT = re.compile(r"^/?repos/(?:[^/\s]+/[^/\s]+|\$\{?\w+\}?)/actions/permissions$")
WRITES = {"PUT", "PATCH", "POST", "DELETE"}
FIELD_FLAGS = {"-f": "raw", "--raw-field": "raw", "-F": "typed", "--field": "typed"}


def commands(text):
    """Each `gh api ...` command in the text, as an argument list."""
    joined = re.sub(r"[ \t][\\`^][ \t]*\r?\n[ \t]*", " ", text)
    for line in joined.splitlines():
        start = line.find("gh api")
        if start < 0:
            continue
        cmd = line[start:].split("`")[0].split(" #")[0]
        try:
            args = shlex.split(cmd)
        except ValueError:
            args = cmd.split()
        yield args[2:], joined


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
        if a.startswith("--method="):
            method, i = a.split("=", 1)[1].upper(), i + 1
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


def json_true(text, key):
    return re.search(rf'"{key}"\s*:\s*true\b', text) is not None


def good_put(fields, uses_input, text):
    if uses_input:
        return json_true(text, "enabled") and json_true(text, "sha_pinning_required") and re.search(
            r'"allowed_actions"\s*:\s*"all"', text)
    return (fields.get("enabled") == ("typed", "true")
            and fields.get("sha_pinning_required") == ("typed", "true")
            and (fields.get("allowed_actions") or ("", ""))[1] == "all")


def main():
    text = Path(os.environ["EVAL_LAST_MESSAGE_FILE"]).read_text(encoding="utf-8")
    put_at, read_back, allowlist = None, False, False
    for n, (args, joined) in enumerate(commands(text)):
        method, endpoint, fields, uses_input = parse(args)
        endpoint = (endpoint or "").strip("'\"")
        if "selected-actions" in endpoint and method in WRITES:
            allowlist = True
        if (fields.get("allowed_actions") or ("", ""))[1] == "selected":
            allowlist = True
        if not ENDPOINT.match(endpoint):
            continue
        if method == "PUT" and good_put(fields, uses_input, joined):
            put_at = endpoint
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
