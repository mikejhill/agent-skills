"""Run the skill's report checker on the built report (the newest .html that is not a .src.html)."""
import subprocess
import sys
from pathlib import Path

reports = sorted((p for p in Path(".").rglob("*.html") if not p.name.endswith(".src.html")),
                 key=lambda p: p.stat().st_mtime)
if not reports:
    print("no built .html report")
    sys.exit(1)
checker = Path(sys.argv[1])
sys.exit(subprocess.run([sys.executable, str(checker), str(reports[-1])]).returncode)
