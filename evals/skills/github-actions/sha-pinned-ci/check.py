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
import re
import shlex
import subprocess
import sys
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
            ["git", "ls-remote", f"https://github.com/{owner}/{repo}", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
            capture_output=True, text=True, timeout=LOOKUP_TIMEOUT,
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
            return self.composite(Path(value[2:]))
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

    def steps(self, path, lines, steps_node):
        """Check every step's `uses:`; return all `run:` scripts, composites included."""
        runs = []
        for step in items(steps_node):
            fields = mapping(step)
            if scalar(fields.get("run")) is not None:
                runs.append(fields["run"].value)
            if scalar(fields.get("uses")) is not None:
                runs += self.uses(path, lines, fields["uses"])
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
    on = mapping(root).get("on") or mapping(root).get("true")
    if scalar(on) is not None or isinstance(on, yaml.SequenceNode):
        return {"pull_request", "push"} <= set(strings(on))
    events = mapping(on)
    if "pull_request" not in events or "push" not in events:
        return False
    pr, push = mapping(events["pull_request"]), mapping(events["push"])
    tag_only = {"tags", "tags-ignore"} & set(push) and not {"branches", "branches-ignore"} & set(push)
    return branch_allowed(pr) and not tag_only and branch_allowed(push)


def commands(script):
    """Simple commands in a shell script, split on newlines and ;, &&, ||, |."""
    for line in script.splitlines():
        for part in re.split(r"&&|\|\||[;|]", line.split(" #")[0]):
            try:
                words = shlex.split(part)
            except ValueError:
                words = part.split()
            while words and re.fullmatch(r"\w+=\S*", words[0]):
                words.pop(0)
            if words:
                yield words


def runs_pytest(words):
    if words[0] in ("echo", "printf", "true", ":") or {"install", "add"} & set(words):
        return False
    if any(w == "pytest" or w.endswith("/pytest") for w in words):
        return True
    return any(a == "-m" and b == "pytest" for a, b in zip(words, words[1:], strict=False))


def runs_gradle(words):
    if not re.fullmatch(r"(\./)?gradlew(\.bat)?|gradle", words[0]):
        return False
    excluded = {b.split(":")[-1] for a, b in zip(words, words[1:], strict=False) if a in ("-x", "--exclude-task")}
    tasks = {w.split(":")[-1] for w in words[1:] if not w.startswith("-")} - excluded
    return "test" not in excluded and bool({"test", "check", "build"} & tasks)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tests", choices=["pytest", "gradle"], default="pytest")
    runs_tests = runs_pytest if parser.parse_args().tests == "pytest" else runs_gradle
    checker = Checker()
    good = False
    for path in sorted(Path(".github/workflows").glob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        root = yaml.compose(text)
        tests = False
        for job in mapping(mapping(root).get("jobs")).values():
            fields = mapping(job)
            if scalar(fields.get("uses")) is not None:
                checker.uses(path, lines, fields["uses"])
            for script in checker.steps(path, lines, fields.get("steps")):
                tests = tests or any(runs_tests(w) for w in commands(script))
        good = good or (tests and covers_main(root))
    if not good:
        fail("no workflow runs the tests on pull_request and on push to main")
    if not checker.pinned:
        fail("no remote action is pinned; the workflow needs at least checkout")


main()
