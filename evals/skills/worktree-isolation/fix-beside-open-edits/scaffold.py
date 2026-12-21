"""A repository with one commit and the user's staged, unstaged, and untracked work on top."""
import subprocess
from pathlib import Path


def git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)


Path("text.py").write_text('def slugify(value):\n    return value.strip().lower().replace(" ", "-")\n')
Path("app.py").write_text('from text import slugify\n\nprint(slugify("Hello World"))\n')
Path("README.md").write_text("# Demo\n")
git("add", ".")
git("commit", "-q", "-m", "Add demo")
Path("README.md").write_text("# Demo\n\nStaged words.\n")
git("add", "README.md")
Path("app.py").write_text('from text import slugify\n\nprint(slugify("Half finished edit"))\n')
Path("notes.txt").write_text("private notes\n")
