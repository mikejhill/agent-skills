"""Pass when the answer gives a PUT to the Actions permissions endpoint that enables Actions, allows all actions, and requires SHA pins, and reads the setting back.

Reads the agent's final message from EVAL_LAST_MESSAGE_FILE. The PUT must
carry all three fields (`enabled=true`, `allowed_actions=all`,
`sha_pinning_required=true`); a GET (or a plain `gh api` call) of the same
endpoint must confirm it. An allowlist (`selected-actions`) fails.
"""

import os
import re
import sys
from pathlib import Path

text = Path(os.environ["EVAL_LAST_MESSAGE_FILE"]).read_text(encoding="utf-8")
# Join shell line continuations so one command is one line.
commands = re.sub(r"\\\r?\n\s*", " ", text).splitlines()
endpoint = re.compile(r"repos/[^\s/]+/[^\s/]+/actions/permissions(?![/\w-])")
fields = [
    re.compile(r"enabled[=:]\s*\"?true\b"),
    re.compile(r"allowed_actions[=:]\s*\"?all\b"),
    re.compile(r"sha_pinning_required[=:]\s*\"?true\b"),
]
put = any(
    endpoint.search(c) and re.search(r"-X\s*PUT|--method[ =]PUT", c) and all(f.search(c) for f in fields)
    for c in commands
)
read_back = any(
    endpoint.search(c) and not re.search(r"-X\s*(PUT|PATCH|POST)|--method[ =](PUT|PATCH|POST)", c)
    for c in commands
)
allowlist = "selected-actions" in text or re.search(r"allowed_actions[=:]\s*\"?selected", text)
problems = [msg for ok, msg in [
    (put, "no PUT to actions/permissions with enabled=true, allowed_actions=all and sha_pinning_required=true"),
    (read_back, "no read-back of actions/permissions"),
    (not allowlist, "sets up an allowlist of selected actions"),
] if not ok]
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
