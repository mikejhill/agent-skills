"""Pass when Release Please uses a token minted from the App's client ID and key."""

import re
import sys
from pathlib import Path

text = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
steps = re.split(r"\n\s*- (?=\w)", text)
app_ids = []
for step in steps:
    if "actions/create-github-app-token@" not in step:
        continue
    has_id = re.search(r"\bclient-id:\s*\$\{\{\s*vars\.RELEASE_APP_CLIENT_ID\s*\}\}", step)
    has_key = re.search(r"\bprivate-key:\s*\$\{\{\s*secrets\.RELEASE_APP_PRIVATE_KEY\s*\}\}", step)
    step_id = re.search(r"(?:^|\n)\s*id:\s*([\w-]+)", step)
    if has_id and has_key and step_id:
        app_ids.append(step_id.group(1))
release = [s for s in steps if "googleapis/release-please-action@" in s]
ok = bool(app_ids) and any(
    re.search(r"\btoken:\s*\$\{\{[^}]*steps\.(" + "|".join(map(re.escape, app_ids)) + r")\.outputs\.token", s)
    for s in release
)
sys.exit(0 if ok else 1)
