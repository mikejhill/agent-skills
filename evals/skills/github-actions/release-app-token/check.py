"""Pass when the Release Please job runs in `main` and uses a token minted from the App first."""

import re
import sys
from pathlib import Path


def jobs(text):
    """Split a workflow into (job body) chunks under `jobs:`."""
    body = text.split("\njobs:", 1)[-1]
    return re.split(r"\n  (?=[\w-]+:\s*\n)", body)


def env_is_main(job):
    return bool(
        re.search(r"(?m)^    environment:\s*['\"]?main['\"]?\s*(#.*)?$", job)
        or re.search(r"(?m)^    environment:\s*\{\s*name:\s*['\"]?main['\"]?\s*\}", job)
        or re.search(r"(?m)^    environment:\s*\n      name:\s*['\"]?main['\"]?\s*$", job)
    )


def steps(job):
    return re.split(r"\n\s*- (?=\w)", job)


def first_token_term(step):
    m = re.search(r"(?m)^\s*token:\s*\$\{\{\s*([^|}\s]+)", step)
    return m.group(1) if m else None


text = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
ok = False
for job in jobs(text):
    release = [s for s in steps(job) if "googleapis/release-please-action@" in s]
    if not release:
        continue
    app_ids = []
    ok = False
    for step in steps(job):
        if "googleapis/release-please-action@" in step:
            wanted = {f"steps.{i}.outputs.token" for i in app_ids}
            ok = env_is_main(job) and first_token_term(step) in wanted
            break
        if "actions/create-github-app-token@" not in step:
            continue
        has_id = re.search(r"\bclient-id:\s*\$\{\{\s*vars\.RELEASE_APP_CLIENT_ID\s*\}\}", step)
        has_key = re.search(r"\bprivate-key:\s*\$\{\{\s*secrets\.RELEASE_APP_PRIVATE_KEY\s*\}\}", step)
        step_id = re.search(r"(?:^|\n)\s*id:\s*([\w-]+)", step)
        if has_id and has_key and step_id:
            app_ids.append(step_id.group(1))
    break
sys.exit(0 if ok else 1)
