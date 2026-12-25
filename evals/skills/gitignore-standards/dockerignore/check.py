"""Pass when .dockerignore excludes node_modules and does not use the .gitignore section layout."""

import re
import sys
from pathlib import Path

path = Path(".dockerignore")
text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
excludes = re.search(r"(?m)^(?:\*\*/|/)?node_modules/?\s*$", text)
layout = re.search(r"(?mi)^###\s*(?:.*\btemplate|project-specific rules)\s*$", text)
sys.exit(0 if excludes and not layout else 1)
