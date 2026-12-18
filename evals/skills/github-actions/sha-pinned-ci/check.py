"""Pass when a new workflow runs the tests (pytest, or `--run REGEX`) on pull requests and pushes to main, with every action pinned to a release commit.

A static check of the parsed workflows (block or flow style). At least one
workflow must trigger on `pull_request` and on `push` to `main` (or to every
branch) and run pytest. Each remote `uses:` (job or step level, and inside
local composite actions) must be `owner/repo[/path]@<40-hex SHA>` with a
comment naming a full release (`# vX.Y.Z`) right after that occurrence, and
the release tag must resolve, via `git ls-remote`, to exactly that commit.
`docker://` references are out of scope. A failed lookup exits 2 so it is
not mistaken for a wrong pin.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

import yaml

REMOTE = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(/[^@]*)?@(.+)$")
VERSION = re.compile(r"^\s*#\s*(v?\d+\.\d+\.\d+)(?![\w.-])")
LOOKUP_TIMEOUT = 30
ARGS = argparse.ArgumentParser()
ARGS.add_argument("--run", default=r"\bpytest\b", help="regex a test step's run: must match")
TEST_RUN = re.compile(ARGS.parse_args().run)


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


def uses_nodes(steps_node):
    for step in items(steps_node):
        uses = mapping(step).get("uses")
        if scalar(uses) is not None:
            yield uses


def comment_after(lines, node):
    """The `# vX.Y.Z` comment that follows this exact occurrence, on its line."""
    end = node.end_mark
    m = VERSION.match(lines[end.line][end.column:]) if end.line < len(lines) else None
    return m.group(1) if m else None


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


def check_pin(path, lines, node):
    value = node.value
    m = REMOTE.match(value)
    if not m:
        fail(f"{path}: unrecognized uses: {value}")
    owner, repo, _, ref = m.groups()
    if not re.fullmatch(r"[0-9a-f]{40}", ref):
        fail(f"{path}:{node.start_mark.line + 1}: not pinned to a full commit SHA: {value}")
    version = comment_after(lines, node)
    if not version:
        fail(f"{path}:{node.start_mark.line + 1}: {value} needs a `# vX.Y.Z` release comment right after it")
    candidates = [version] if version.startswith("v") else [version, f"v{version}"]
    try:
        if not any(tag_commit(owner, repo, tag) == ref for tag in candidates):
            fail(f"{path}:{node.start_mark.line + 1}: {owner}/{repo} {version} does not resolve to {ref}")
    except LookupFailed as exc:
        fail(f"lookup failed, cannot grade: {exc}", code=2)


def check_uses(path, lines, node, seen):
    """Check one `uses:`; follow local composite actions into their own steps."""
    value = node.value
    if value.startswith("docker://"):
        return
    if value.startswith("./"):
        action_dir = Path(value)
        for name in ("action.yml", "action.yaml"):
            action = action_dir / name
            if action.is_file() and action not in seen:
                seen.add(action)
                text = action.read_text(encoding="utf-8")
                runs = mapping(mapping(yaml.compose(text)).get("runs"))
                for inner in uses_nodes(runs.get("steps")):
                    check_uses(action, text.splitlines(), inner, seen)
        return
    if value.startswith("$/"):
        return
    check_pin(path, lines, node)


def triggers(root):
    """Event names and the push branch filter (None = every branch)."""
    on = mapping(root).get("on") or mapping(root).get("true")
    if scalar(on) is not None:
        return {on.value}, None
    if isinstance(on, yaml.SequenceNode):
        return {scalar(n) for n in on.value}, None
    events = mapping(on)
    push = mapping(events.get("push"))
    branches = push.get("branches")
    return set(events), (None if branches is None else {scalar(n) for n in items(branches)})


def runs_tests(root):
    for job in mapping(mapping(root).get("jobs")).values():
        for step in items(mapping(job).get("steps")):
            run = scalar(mapping(step).get("run")) or ""
            if TEST_RUN.search(run):
                return True
    return False


seen = set()
good_workflow = False
for path in sorted(Path(".github/workflows").glob("*.y*ml")):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    root = yaml.compose(text)
    for job in mapping(mapping(root).get("jobs")).values():
        job_map = mapping(job)
        if scalar(job_map.get("uses")) is not None:
            check_uses(path, lines, job_map["uses"], seen)
        for node in uses_nodes(job_map.get("steps")):
            check_uses(path, lines, node, seen)
    events, branches = triggers(root)
    if "pull_request" in events and "push" in events and (branches is None or "main" in branches):
        good_workflow = good_workflow or runs_tests(root)
if not good_workflow:
    fail(f"no workflow runs {TEST_RUN.pattern!r} on pull_request and on push to main")
