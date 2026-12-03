"""Run the skill's report checker on the built report, incident-report.html."""
import subprocess
import sys
from pathlib import Path

report = Path("incident-report.html")
if not report.is_file():
    print("incident-report.html was not created")
    sys.exit(1)
checker = Path(sys.argv[1])
sys.exit(subprocess.run([sys.executable, str(checker), str(report)]).returncode)
