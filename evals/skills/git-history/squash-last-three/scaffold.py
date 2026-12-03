"""Create a repo with four commits."""
import subprocess
from pathlib import Path

def git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)

for i, name in enumerate(["setup", "lexer", "parser tests", "parser"], 1):
    Path(f"f{i}.txt").write_text(name + "\n")
    git("add", ".")
    git("commit", "-q", "-m", f"Add {name}")
