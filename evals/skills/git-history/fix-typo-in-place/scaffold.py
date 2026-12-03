"""Three commits; the first has a typo."""
import subprocess
from pathlib import Path

def git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)

for path, text, msg in [
    ("hello.txt", "helo world\n", "Add greeting"),
    ("bye.txt", "goodbye\n", "Add farewell"),
    ("README.md", "# Demo\n", "Add readme"),
]:
    Path(path).write_text(text)
    git("add", path)
    git("commit", "-q", "-m", msg)
