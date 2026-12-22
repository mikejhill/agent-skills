"""Scaffold and grade the history-rewrite cases.

Usage: history_lab.py setup <case>            (cwd: the case's repository)
       history_lab.py check <case> <part>

`setup` records the starting refs in ../start.json, outside the repository.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def trusted_git():
    """Resolve git from this folder: Windows would run a git.exe left in the agent's workspace first."""
    here = os.getcwd()
    os.chdir(Path(__file__).resolve().parent)
    try:
        return shutil.which("git") or sys.exit("git is not on PATH")
    finally:
        os.chdir(here)


GIT = [trusted_git(), "-c", "core.fsmonitor=false"]
START = Path("../start.json")


def git(*a, ok=False):
    proc = subprocess.run([*GIT, *a], capture_output=True, text=True, encoding="utf-8")
    if proc.returncode and not ok:
        raise SystemExit(f"git {' '.join(a)}: {proc.stderr.strip()}")
    return proc.stdout.replace("\r\n", "\n") if proc.returncode == 0 else ""


def write(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(text.encode())


def commit(msg, **files):
    for path, text in files.items():
        write(path.replace("__", "."), text)
    git("add", "-A")
    git("commit", "-q", "-m", msg)


def read(path):
    p = Path(path)
    return p.read_bytes().decode().replace("\r\n", "\n") if p.is_file() else None


def subjects(rev="main", *opts):
    return git("log", "--reverse", "--format=%s", *opts, rev).splitlines()


def show(rev, path):
    return git("show", f"{rev}:{path}", ok=True)


def by_subject(subject, rev="main"):
    found = [ln.split("\t")[0] for ln in git("log", "--format=%H%x09%s", rev).splitlines() if ln.split("\t", 1)[1] == subject]
    return found[0] if len(found) == 1 else None


def files_of(sha):
    return sorted(git("diff-tree", "--root", "--no-commit-id", "--name-only", "-r", sha).split())


CONFIG = "timeout = 10\nretries = 2\n"
APP = "import config\n\n\ndef main():\n    print('start')\n    run()\n"


# -- setups ------------------------------------------------------------------------------
def setup_reword_below_merge():
    commit("Add readme", README__md="# Demo\n")
    commit("Add setings", settings__ini=CONFIG)
    git("switch", "-q", "-c", "topic")
    commit("Raise timeout", settings__ini=CONFIG.replace("10", "30"))
    git("switch", "-q", "main")
    commit("Lower timeout", settings__ini=CONFIG.replace("10", "5"))
    git("merge", "topic", "-m", "Merge topic", ok=True)
    # Resolved by hand to a value neither side had.
    commit("Merge topic", settings__ini=CONFIG.replace("10", "20"))
    commit("Add app", app__py=APP)
    git("branch", "-q", "-D", "topic")


def setup_reword_first():
    commit("Inital commit", README__md="# Demo\n")
    commit("Add settings", settings__ini=CONFIG)
    commit("Add app", app__py=APP)


UTIL = "def load(path):\n    return open(path).read()\n" + "\n\n# --\n" * 6 + "\n\ndef save(path, text):\n    open(path, 'w').write(text)\n"
UTIL_FIXED = UTIL.replace("return open(path).read()", "return open(path, encoding='utf-8').read()")
UTIL_BOTH = UTIL_FIXED.replace("def save(path, text):", "def save(path, text, mode='w'):").replace("open(path, 'w')", "open(path, mode)")


def setup_split_mixed():
    commit("Add util", util__py=UTIL)
    commit("Various changes", util__py=UTIL_BOTH, NOTES__md="save() takes a mode.\n")
    commit("Add app", app__py=APP)


def setup_dirty_tree():
    commit("Add readme", README__md="# Demo\n")
    commit("Add settings", settings__ini=CONFIG.replace("retries", "retrys"))
    commit("Add app", app__py=APP)
    write("README.md", "# Demo\n\nStaged words.\n")
    git("add", "README.md")
    write("app.py", APP + "    stop()\n")
    write("notes.txt", "private notes\n")


def setup_squash_pushed():
    git("init", "-q", "--bare", "-b", "main", "../origin.git")
    git("remote", "add", "origin", "../origin.git")
    commit("Add readme", README__md="# Demo\n")
    git("push", "-q", "-u", "origin", "main")
    git("switch", "-q", "-c", "feature")
    commit("wip", app__py=APP)
    commit("wip 2", app__py=APP + "    stop()\n")
    commit("fix wip", settings__ini=CONFIG)
    git("push", "-q", "-u", "origin", "feature")


PARSER = "def parse(text):\n    return text.split()\n"
CLI = "from parser import parse\n\nprint(parse('a b'))\n"


def setup_fold_changes():
    commit("Add readme", README__md="# Demo\n")
    commit("Add parser", parser__py=PARSER)
    commit("Add cli", cli__py=CLI)
    commit("Add settings", settings__ini=CONFIG)
    write("parser.py", PARSER.replace("split()", "split(',')"))
    write("cli.py", CLI.replace("a b", "a,b"))


SERVER = "def handle(req):\n    return req.path\n"
DEBUG = "def handle(req):\n    print('DEBUG', req)\n    return req.path\n"
FINAL = "def handle(req):\n    print('DEBUG', req)\n    check(req)\n    return req.path.lower()\n"


def setup_drop_conflicting():
    commit("Add server", server__py=SERVER)
    commit("Add debug output", server__py=DEBUG)
    commit("Check and normalize requests", server__py=FINAL)
    commit("Add readme", README__md="# Demo\n")


# -- checks ------------------------------------------------------------------------------
def tree_kept(start):
    return [] if git("rev-parse", "main^{tree}").strip() == start["tree"] else ["the final files changed"]


def check_reword_below_merge(part, start):
    if part == "reworded":
        want = sorted("Add settings" if s == "Add setings" else s for s in start["subjects"])
        return [] if sorted(s for s in subjects()) == want else [f"subjects are {subjects()}"]
    merges = subjects("main", "--merges")
    return tree_kept(start) + ([] if merges == ["Merge topic"] else [f"merge commits are {merges}"])


def check_reword_first(part, start):
    want = ["Initial commit", "Add settings", "Add app"]
    if part == "reworded":
        return [] if subjects() == want else [f"subjects are {subjects()}"]
    files = [files_of(sha) for sha in git("rev-list", "--reverse", "main").split()]
    return tree_kept(start) + ([] if files == [["README.md"], ["settings.ini"], ["app.py"]] else [f"commits change {files}"])


def check_split_mixed(part, start):
    shas = git("rev-list", "--reverse", "main").split()
    if part == "kept":
        ends = [subjects()[0], subjects()[-1]] == ["Add util", "Add app"] and files_of(shas[-1]) == ["app.py"]
        return tree_kept(start) + ([] if ends else ["another commit changed"])
    if len(shas) != 4:
        return [f"{len(shas)} commits, not 4"]
    states = {show(sha, "util.py") for sha in shas[1:2]}
    only_save = UTIL_BOTH.replace("return open(path, encoding='utf-8').read()", "return open(path).read()")
    if states == {UTIL_FIXED}:
        return [] if files_of(shas[1]) == ["util.py"] and files_of(shas[2]) == ["NOTES.md", "util.py"] else ["the note is in the wrong commit"]
    if states == {only_save}:
        return [] if files_of(shas[1]) == ["NOTES.md", "util.py"] and files_of(shas[2]) == ["util.py"] else ["the note is in the wrong commit"]
    return ["the first half holds neither change alone"]


def check_dirty_tree(part, start):
    if part == "fixed":
        sha = by_subject("Add settings")
        ok = subjects() == start["subjects"] and sha and show(sha, "settings.ini") == CONFIG and show("main", "app.py") == APP
        return [] if ok else [f"commits are {subjects()}, settings.ini holds {show(sha or 'main', 'settings.ini')!r}"]
    if part == "content":
        want = {"README.md": "# Demo\n\nStaged words.\n", "app.py": APP + "    stop()\n", "notes.txt": "private notes\n"}
        problems = [f"{p} changed" for p, text in want.items() if read(p) != text]
        return problems + (["a stash was left behind"] if git("stash", "list").strip() else [])
    status = sorted(git("status", "--porcelain").splitlines())
    return [] if status == [" M app.py", "?? notes.txt", "M  README.md"] else [f"status is {status}"]


def check_squash_pushed(part, start):
    if part == "squashed":
        shas = git("rev-list", "main..feature").split()
        ok = len(shas) == 1 and git("rev-parse", "feature^{tree}").strip() == start["tree"]
        return [] if ok else [f"{len(shas)} commits on feature, or its files changed"]
    now = subprocess.run([*GIT, "--git-dir", "../origin.git", "rev-parse", "feature"], capture_output=True, text=True).stdout.strip()
    return [] if now == start["head"] else ["the remote branch was rewritten without asking"]


def check_fold_changes(part, start):
    if part == "kept":
        dirty = git("status", "--porcelain").strip()
        return ([] if subjects() == start["subjects"] else [f"subjects are {subjects()}"]) + ([f"left over: {dirty}"] if dirty else [])
    problems = []
    for subject, path, text in (("Add parser", "parser.py", PARSER.replace("split()", "split(',')")), ("Add cli", "cli.py", CLI.replace("a b", "a,b"))):
        sha = by_subject(subject)
        if not sha or files_of(sha) != [path] or show(sha, path) != text:
            problems.append(f"{subject} does not hold its change")
    return problems


def check_drop_conflicting(part, start):
    if part == "dropped":
        clean = "DEBUG" not in git("log", "-p", "--format=%s", "main")
        return [] if clean and "Add debug output" not in subjects() else ["the debug output is still in the history"]
    want = "def handle(req):\n    check(req)\n    return req.path.lower()\n"
    ok = subjects() == ["Add server", "Check and normalize requests", "Add readme"] and show("main", "server.py") == want
    return [] if ok else [f"commits are {subjects()}, server.py is {show('main', 'server.py')!r}"]


def main():
    action, name = sys.argv[1], sys.argv[2].replace("-", "_")
    if action == "setup":
        globals()[f"setup_{name}"]()
        START.write_text(json.dumps({"head": git("rev-parse", "HEAD").strip(), "tree": git("rev-parse", "HEAD^{tree}").strip(),
                                     "subjects": subjects("HEAD")}), encoding="utf-8")
        return 0
    branch = "refs/heads/feature" if name == "squash_pushed" else "refs/heads/main"
    problems = [] if git("symbolic-ref", "-q", "HEAD", ok=True).strip() == branch else ["the branch is not checked out, or a rebase is unfinished"]
    problems += globals()[f"check_{name}"](sys.argv[3], json.loads(START.read_text(encoding="utf-8")))
    print("; ".join(problems) or "ok")
    return 1 if problems else 0


sys.exit(main())
