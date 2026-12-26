"""Pass when a new workflow runs the tests on pull requests to main and pushes to main, with every action pinned to a release commit.

A static check of the parsed workflows (block or flow style). At least one
workflow must trigger on `pull_request` and on `push` so that both cover the
`main` branch (honoring `branches`, `branches-ignore`, `!` patterns, and
tag-only pushes), and one of its jobs must run the tests (`--tests pytest`,
the default, or `--tests gradle`) directly or through a local composite
action. Each remote `uses:` (job or step level, and inside local `./` or `$/`
composite actions) must be `owner/repo[/path]@<40-hex SHA>` with a comment
naming a full release (`# vX.Y.Z`) right after that occurrence, and the
release tag must resolve, via `git ls-remote`, to exactly that commit; at
least one remote action must be pinned. `docker://` references are out of
scope. Exit 75 means the grader could not grade (PyYAML missing, lookup
failed), which the runner records as unscored.
"""

import argparse
import functools
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML is required: python -m pip install pyyaml")
    sys.exit(75)

REMOTE = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(/[^@]*)?@(.+)$")
VERSION = re.compile(r"^[\s}\],]*#\s*(v?\d+\.\d+\.\d+)(?![\w.-])")
LOOKUP_TIMEOUT = 20
NOT_GRADED = 75
# Run git outside the agent's repository, so its local config cannot redirect lookups.
CLEAN_DIR = tempfile.mkdtemp(prefix="sha-pin-grader-")


def trusted_git():
    """Resolve git from PATH while standing in the clean directory, so a git in the workspace never runs."""
    here = os.getcwd()
    os.chdir(CLEAN_DIR)
    try:
        found = shutil.which("git")
    finally:
        os.chdir(here)
    if not found:
        print("git is required to verify release tags")
        sys.exit(75)
    return found


GIT = trusted_git()
DISABLED = {"false", "${{ false }}", "${{false}}"}
PR_TYPES = {"opened", "synchronize"}


class LookupFailed(Exception):
    pass


def fail(msg, code=1):
    print(msg)
    sys.exit(code)


def mapping(node):
    """Key string to value node for a YAML mapping node, else {}."""
    if not isinstance(node, yaml.MappingNode):
        return {}
    return {k.value: v for k, v in node.value if isinstance(k, yaml.ScalarNode)}


def items(node):
    return node.value if isinstance(node, yaml.SequenceNode) else []


def scalar(node):
    return node.value if isinstance(node, yaml.ScalarNode) else None


def strings(node):
    """A scalar or a sequence of scalars, as a list of strings."""
    if scalar(node) is not None:
        return [node.value]
    return [scalar(n) for n in items(node) if scalar(n) is not None]


def comment_after(lines, node):
    """The `# vX.Y.Z` comment that follows this exact occurrence, on its line."""
    end = node.end_mark
    m = VERSION.match(lines[end.line][end.column:]) if end.line < len(lines) else None
    return m.group(1) if m else None


@functools.lru_cache(maxsize=None)
def tag_commit(owner, repo, tag):
    try:
        proc = subprocess.run(
            [GIT, "ls-remote", f"https://github.com/{owner}/{repo}", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
            capture_output=True, text=True, timeout=LOOKUP_TIMEOUT, cwd=CLEAN_DIR,
        )
    except subprocess.TimeoutExpired as exc:
        raise LookupFailed(f"git ls-remote {owner}/{repo} timed out") from exc
    if proc.returncode != 0:
        raise LookupFailed(f"git ls-remote {owner}/{repo} failed: {proc.stderr.strip()}")
    refs = dict(reversed(line.split("\t")) for line in proc.stdout.splitlines() if "\t" in line)
    return refs.get(f"refs/tags/{tag}^{{}}") or refs.get(f"refs/tags/{tag}")


class Checker:
    """Checks pins across workflows and the local composite actions they use."""

    def __init__(self):
        self.pinned = 0
        self.composites = {}

    def pin(self, path, lines, node):
        value = node.value
        m = REMOTE.match(value)
        where = f"{path}:{node.start_mark.line + 1}"
        if not m:
            fail(f"{where}: unrecognized uses: {value}")
        owner, repo, _, ref = m.groups()
        if not re.fullmatch(r"[0-9a-f]{40}", ref):
            fail(f"{where}: not pinned to a full commit SHA: {value}")
        version = comment_after(lines, node)
        if not version:
            fail(f"{where}: {value} needs a `# vX.Y.Z` release comment right after it")
        candidates = [version] if version.startswith("v") else [version, f"v{version}"]
        try:
            if not any(tag_commit(owner, repo, tag) == ref for tag in candidates):
                fail(f"{where}: {owner}/{repo} {version} does not resolve to {ref}")
        except LookupFailed as exc:
            fail(f"lookup failed, cannot grade: {exc}", code=NOT_GRADED)
        self.pinned += 1

    def uses(self, path, lines, node):
        """Check one `uses:`; return the `run:` scripts of a local composite it names."""
        value = node.value
        if value.startswith("docker://"):
            return []
        if value.startswith(("./", "$/")):
            local = Path(value[2:])
            if local.suffix in (".yml", ".yaml"):
                return self.workflow(local)
            return self.composite(local)
        self.pin(path, lines, node)
        return []

    def composite(self, action_dir):
        if action_dir in self.composites:
            return self.composites[action_dir]
        self.composites[action_dir] = []
        runs = []
        for name in ("action.yml", "action.yaml"):
            action = action_dir / name
            if action.is_file():
                text = action.read_text(encoding="utf-8")
                steps = mapping(mapping(yaml.compose(text)).get("runs")).get("steps")
                runs = self.steps(action, text.splitlines(), steps)
                break
        self.composites[action_dir] = runs
        return runs

    def workflow(self, path):
        """A local reusable workflow: check its jobs; return their `run:` scripts."""
        if path in self.composites:
            return self.composites[path]
        self.composites[path] = []
        runs = self.jobs(path, yaml.compose(path.read_text(encoding="utf-8")) if path.is_file() else None)
        self.composites[path] = runs
        return runs

    def jobs(self, path, root):
        """Check every enabled job; return its `run:` scripts."""
        lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        runs = []
        for job in mapping(mapping(root).get("jobs")).values():
            fields = mapping(job)
            if (scalar(fields.get("if")) or "").strip() in DISABLED:
                continue
            if scalar(fields.get("uses")) is not None:
                runs += self.uses(path, lines, fields["uses"])
            runs += self.steps(path, lines, fields.get("steps"))
        return runs

    def steps(self, path, lines, steps_node):
        """Check every step's `uses:`; return all `run:` scripts, composites included."""
        runs = []
        for step in items(steps_node):
            fields = mapping(step)
            # GitHub resolves every action before conditions run, so pins are checked even on disabled steps.
            nested = self.uses(path, lines, fields["uses"]) if scalar(fields.get("uses")) is not None else []
            if (scalar(fields.get("if")) or "").strip() in DISABLED:
                continue
            runs += nested
            if scalar(fields.get("run")) is not None:
                runs.append(fields["run"].value)
        return runs


def glob_match(pattern, name):
    """GitHub branch filter: `**` any, `*` any but `/`, `?` one character."""
    rx = re.escape(pattern).replace(r"\*\*", ".*").replace(r"\*", "[^/]*").replace(r"\?", ".")
    return re.fullmatch(rx, name) is not None


def branch_allowed(filters, branch="main"):
    """Whether a pull_request/push trigger with these filters covers the branch."""
    if "branches-ignore" in filters:
        return not any(glob_match(p, branch) for p in strings(filters["branches-ignore"]))
    if "branches" in filters:
        allowed = False
        for p in strings(filters["branches"]):
            if p.startswith("!"):
                allowed = allowed and not glob_match(p[1:], branch)
            elif glob_match(p, branch):
                allowed = True
        return allowed
    return True


def covers_main(root):
    on = mapping(root).get("on")  # GitHub reads only the literal key
    if scalar(on) is not None or isinstance(on, yaml.SequenceNode):
        return {"pull_request", "push"} <= set(strings(on))
    events = mapping(on)
    if "pull_request" not in events or "push" not in events:
        return False
    pr, push = mapping(events["pull_request"]), mapping(events["push"])
    if "types" in pr and not PR_TYPES <= set(strings(pr["types"])):
        return False
    if {"paths", "paths-ignore"} & (set(pr) | set(push)):
        return False
    tag_only = {"tags", "tags-ignore"} & set(push) and not {"branches", "branches-ignore"} & set(push)
    return branch_allowed(pr) and not tag_only and branch_allowed(push)


def commands(script):
    """Simple commands in a shell script, split on newlines and ;, &&, ||, |."""
    for line in script.splitlines():
        if line.lstrip().startswith("#"):
            continue
        for part in re.split(r"&&|\|\||[;|]", line.split(" #")[0]):
            try:
                words = shlex.split(part, comments=True)
            except ValueError:
                words = part.split()
            while words and re.fullmatch(r"\w+=\S*", words[0]):
                words.pop(0)
            if words:
                yield words


INFO_ONLY = {"--version", "-V", "--help", "-h", "--collect-only", "--co", "--fixtures", "--markers"}


def runs_pytest(words):
    if words[0] in ("echo", "printf", "true", ":", "command", "which", "type"):
        return False
    if {"install", "add", "show", "list", "freeze"} & set(words) or INFO_ONLY & set(words):
        return False
    if any(w == "pytest" or w.endswith("/pytest") for w in words):
        return True
    return any(a == "-m" and b == "pytest" for a, b in zip(words, words[1:], strict=False))


def runs_gradle(words):
    if words[0] in ("bash", "sh") and words[1:2] in (["gradlew"], ["./gradlew"]):
        words = ["./gradlew", *words[2:]]  # a wrapper without its executable bit runs through a shell
    if not re.fullmatch(r"(\./)?gradlew(\.bat)?|gradle", words[0]):
        return False
    if {"--dry-run", "-m", "--help", "-h", "--version", "-v"} & set(words):
        return False
    excluded = {b.split(":")[-1] for a, b in zip(words, words[1:], strict=False) if a in ("-x", "--exclude-task")}
    excluded |= {w.split("=", 1)[1].split(":")[-1] for w in words if w.startswith(("--exclude-task=", "-x="))}
    if {"test", "check"} & excluded:
        return False
    if words[0].startswith("./gradlew") and not Path(words[0]).is_file():
        return False  # the wrapper must exist for ./gradlew to run
    values = {b for a, b in zip(words, words[1:], strict=False) if a in ("-p", "--project-dir", "-D", "-P")}
    tasks = {w.split(":")[-1] for w in words[1:] if not w.startswith("-") and w not in values}
    return bool({"test", "check", "build"} & tasks)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tests", choices=["pytest", "gradle"], default="pytest")
    runs_tests = runs_pytest if parser.parse_args().tests == "pytest" else runs_gradle
    checker = Checker()
    good = False
    seen = []
    for path in sorted(Path(".github/workflows").glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        root = yaml.compose(text)
        scripts = checker.jobs(path, root)
        tests = any(runs_tests(w) for script in scripts for w in commands(script))
        good = good or (tests and covers_main(root))
        seen.append(f"{path.name}: covers main={covers_main(root)}, runs tests={tests}, scripts={scripts}")
    if not good:
        fail(f"no workflow runs the tests on pull_request and on push to main; {'; '.join(seen)[:1500]}")
    if not checker.pinned:
        fail("no remote action is pinned; the workflow needs at least checkout")


main()
