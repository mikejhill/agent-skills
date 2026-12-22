"""See ../history_lab.py."""
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1] / "history_lab.py"
sys.exit(subprocess.run([sys.executable, str(LAB), "setup", "reword-below-merge"]).returncode)
