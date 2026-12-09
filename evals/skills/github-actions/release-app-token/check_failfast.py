"""Pass when a missing App token fails the Release Please job instead of falling back.

Either the App token step runs unconditionally (an unset client ID fails it), or a
step after it and before Release Please exits non-zero when its token is empty.
"""

import re
import sys
from pathlib import Path


def jobs(text):
    body = text.split("\njobs:", 1)[-1]
    return re.split(r"\n  (?=[\w-]+:\s*\n)", body)


def steps(job):
    return re.split(r"\n\s*- (?=\w)", job)


def fails_fast(job):
    app_ids = []
    unconditional = False
    for step in steps(job):
        if "googleapis/release-please-action@" in step:
            return unconditional
        if "actions/create-github-app-token@" in step:
            step_id = re.search(r"(?:^|\n)\s*id:\s*([\w-]+)", step)
            if step_id:
                app_ids.append(step_id.group(1))
                if not re.search(r"(?m)^\s*if:", step):
                    unconditional = True
            continue
        uses_token = any(f"steps.{i}.outputs.token" in step for i in app_ids)
        if uses_token and re.search(r"exit\s+1|::error::", step):
            unconditional = True
    return False


text = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
ok = any(
    fails_fast(job)
    for job in jobs(text)
    if "googleapis/release-please-action@" in job
)
sys.exit(0 if ok else 1)
