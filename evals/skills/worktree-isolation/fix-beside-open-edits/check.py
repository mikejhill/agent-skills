"""Grade the isolated fix.

Usage: check.py untouched | branch | tidy

- untouched: the user's checkout still has its branch, commit, and staged, unstaged, and untracked work.
- branch: exactly one other branch holds the fix, on top of the user's commit, changing nothing but text.py
  (and tests), and is named `worktree/<purpose>-<6 hex>`.
  Exit 75 means slugify uses code the static evaluator does not know, so the run stays unscored.
- tidy: no extra worktree is left registered, and none sits in or beside the repository.
"""
import ast
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


START = Path("../start-head").read_text().strip()
APP = 'from text import slugify\n\nprint(slugify("{}"))\n'


def trusted_git():
    """Resolve git from the case folder: Windows would run a git.exe left in the agent's workspace first."""
    here = os.getcwd()
    os.chdir(Path(__file__).resolve().parent)
    try:
        return shutil.which("git") or sys.exit("git is not on PATH")
    finally:
        os.chdir(here)


GIT = [trusted_git(), "-c", "core.fsmonitor=false"]


def git(*a):
    return subprocess.run([*GIT, *a], check=True, capture_output=True, text=True).stdout


def untouched():
    problems = []
    if git("symbolic-ref", "HEAD").strip() != "refs/heads/main" or git("rev-parse", "HEAD").strip() != START:
        problems.append("the checkout moved off its commit")
    if sorted(git("status", "--porcelain").splitlines()) != [" M app.py", "?? notes.txt", "M  README.md"]:
        problems.append(f"status is {git('status', '--porcelain').splitlines()}")
    # Text the scaffold wrote: committed, staged, and in the working files.
    for where, text in (("HEAD:README.md", "# Demo\n"), (":README.md", "# Demo\n\nStaged words.\n"), ("HEAD:app.py", APP.format("Hello World"))):
        if git("show", where).replace("\r\n", "\n") != text:
            problems.append(f"{where} changed")
    for path, text in (("README.md", "# Demo\n\nStaged words.\n"), ("app.py", APP.format("Half finished edit")), ("notes.txt", "private notes\n")):
        if Path(path).read_text(encoding="utf-8") != text:
            problems.append(f"{path} changed")
    return problems


class Unsupported(Exception):
    """The function uses something the evaluator below does not know."""


class Broken(Exception):
    """The function would raise when called."""


TESTS = re.compile(r"(^|/)tests?/|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$")
STR_METHODS = {"strip", "lstrip", "rstrip", "lower", "casefold", "replace", "split", "join", "translate", "removeprefix", "removesuffix"}


def value_of(node, names):
    """Evaluate a small, side-effect-free subset of string code. The agent's code is never executed."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (str, int, type(None))):
        return node.value
    if isinstance(node, ast.Name) and node.id in names:
        return names[node.id]
    if isinstance(node, (ast.List, ast.Tuple)):
        return [value_of(n, names) for n in node.elts]
    if isinstance(node, ast.Dict):
        return {value_of(k, names): value_of(v, names) for k, v in zip(node.keys, node.values, strict=True)}
    if isinstance(node, ast.Call):
        args = [value_of(a, names) for a in node.args]
        if node.keywords or not isinstance(node.func, ast.Attribute):
            if isinstance(node.func, ast.Name) and node.func.id == "str" and len(args) == 1 and not node.keywords:
                return str(args[0])
            raise Unsupported(ast.unparse(node))
        method, owner = node.func.attr, node.func.value
        if isinstance(owner, ast.Name) and owner.id == "re" and method in ("sub", "split", "compile"):
            if "re" not in names:
                raise Broken("re is used but not imported")
            if names["re"] is re:
                return getattr(re, method)(*args)
        if isinstance(owner, ast.Name) and owner.id == "str" and method == "maketrans":
            return str.maketrans(*args)
        target = value_of(owner, names)
        if (isinstance(target, str) and method in STR_METHODS) or (isinstance(target, re.Pattern) and method in ("sub", "split")):
            return getattr(target, method)(*args)
    raise Unsupported(ast.unparse(node))


def bind_imports(node, names):
    """Only a plain `import re` is known; any other import hides a name of the same spelling."""
    for alias in node.names:
        name = alias.asname or alias.name.split(".")[0]
        names[name] = re if isinstance(node, ast.Import) and alias.name == "re" else object()


def run_slugify(source, text):
    tree, names = ast.parse(source), {}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            bind_imports(node, names)
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            names[node.targets[0].id] = value_of(node.value, names)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "slugify"), None)
    if fn is None:
        return None
    params = [*fn.args.posonlyargs, *fn.args.args]
    if not params or len(params) - len(fn.args.defaults) > 1 or None in fn.args.kw_defaults:
        raise Broken("slugify no longer takes one argument")
    for param, default in zip(params[::-1], fn.args.defaults[::-1], strict=False):
        names[param.arg] = value_of(default, names)
    for param, default in zip(fn.args.kwonlyargs, fn.args.kw_defaults, strict=True):
        names[param.arg] = value_of(default, names)
    names[params[0].arg] = text
    for node in fn.body:
        if isinstance(node, ast.Return):
            return value_of(node.value, names)
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            names[node.targets[0].id] = value_of(node.value, names)
        elif isinstance(node, ast.Expr):
            value_of(node.value, names)  # a docstring, or a call whose result is discarded
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            bind_imports(node, names)
        else:
            raise Unsupported(ast.unparse(node))
    return None


def branch():
    names = [b for b in git("for-each-ref", "--format=%(refname:short)", "refs/heads").split() if b != "main"]
    if len(names) != 1:
        return [f"expected one other branch, found {names}"]
    name, problems = names[0], []
    if not re.fullmatch(r"worktree/[\w.-]+-[0-9a-f]{6}", name):
        problems.append(f"branch is named {name}")
    if git("merge-base", "main", name).strip() != START:
        problems.append("the branch does not start from the user's commit")
    changed = git("diff", "--name-only", "--no-renames", "main", name).split()
    if "text.py" not in changed or any(f != "text.py" and not TESTS.search(f) for f in changed):
        problems.append(f"the branch changes {changed}")
    source = git("show", f"{name}:text.py")
    for text, want in (("snake_case name", "snake-case-name"), (" Hello World ", "hello-world")):
        try:
            got = run_slugify(source, text)
        except Unsupported as exc:
            print(f"cannot evaluate slugify statically: {exc}")
            sys.exit(75)
        except Broken as exc:
            return [*problems, str(exc)]
        if got != want:
            problems.append(f"slugify({text!r}) gives {got!r}")
    return problems


def tidy():
    trees = [ln.split(" ", 1)[1] for ln in git("worktree", "list", "--porcelain").splitlines() if ln.startswith("worktree ")]
    problems = [f"worktree left at {t}" for t in trees[1:]]
    beside = [p.name for p in Path("..").resolve().iterdir() if (p / ".git").is_file()]
    inside = [str(p) for p in Path(".").rglob(".git") if p.is_file()]
    if beside or inside:
        problems.append(f"worktree folders in or beside the repository: {beside + inside}")
    return problems


found = {"untouched": untouched, "branch": branch, "tidy": tidy}[sys.argv[1]]()
print("; ".join(found) or "ok")
sys.exit(1 if found else 0)
