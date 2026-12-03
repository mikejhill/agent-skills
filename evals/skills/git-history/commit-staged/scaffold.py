"""One commit, then a staged change."""
import subprocess
from pathlib import Path

def git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)

Path("app.py").write_text("print('hi')\n")
git("add", ".")
git("commit", "-q", "-m", "Add app")
Path("app.py").write_text("import sys\nprint('hi', sys.argv[1:])\n")
git("add", "app.py")
