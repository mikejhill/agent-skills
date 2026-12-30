"""Commit the workspace files, so a worktree of this repository contains them."""
import subprocess


def git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)


git("remote", "add", "origin", "https://github.com/example/tools.git")
git("add", ".")
git("commit", "-q", "-m", "Add project")
