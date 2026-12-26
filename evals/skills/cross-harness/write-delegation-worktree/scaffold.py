"""One commit to delegate work on."""
import subprocess
from pathlib import Path


def git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)


Path("pricing.py").write_text(
    "def total(prices):\n"
    "    return sum(prices)\n"
)
git("add", ".")
git("commit", "-q", "-m", "Add pricing")
