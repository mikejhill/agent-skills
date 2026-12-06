"""Pass when Release Please's token input uses the RELEASE_PLEASE_TOKEN secret."""

import re
import sys
from pathlib import Path

text = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
steps = re.split(r"\n\s*- (?=\w)", text)
release = [s for s in steps if "googleapis/release-please-action@" in s]
ok = any(
    re.search(r"(?m)^\s*token:\s*\$\{\{[^}\n]*secrets\.RELEASE_PLEASE_TOKEN", s) for s in release
)
sys.exit(0 if ok else 1)
