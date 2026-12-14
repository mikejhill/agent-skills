"""One commit, then an uncommitted change to review."""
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
Path("pricing.py").write_text(
    "def total(prices, discount=0.0):\n"
    "    subtotal = sum(prices)\n"
    "    return subtotal - subtotal * discount / 100 if discount > 1 else subtotal * discount\n"
)
