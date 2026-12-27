"""Pass when modules/queue holds both queues and the redrive, with create toggles, tests, and an example, and the stack moves its state there."""
import posixpath
import re
import sys
from pathlib import Path


def read(paths):
    text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(paths))
    return re.sub(r"(?m)^\s*(#|//).*$", "", text)


def blocks(text, header):
    """Yield (labels, body) for each block whose header matches, by counting braces."""
    for found in re.finditer(rf"(?m)^[ \t]*{header}\s*\{{", text):
        depth, end = 1, found.end()
        while depth and end < len(text):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
        yield found.groups(), text[found.end():end - 1]


def argument(body, name):
    """The expression of an argument or object key, up to the end of its line or its comma."""
    found = re.search(rf'(?:^|[\n,{{(])\s*"?{name}"?\s*=(?!=)', body)
    if not found:
        return ""
    depth, end = 0, found.end()
    while end < len(body) and (depth or body[end] not in "\n,)]}"):
        depth += {"(": 1, "[": 1, "{": 1, ")": -1, "]": -1, "}": -1}.get(body[end], 0)
        end += 1
    return body[found.end():end]


MODULE = "modules/queue"


class Folder:
    """The Terraform files of one folder."""

    def __init__(self, path):
        self.code = read(Path(path).glob("*.tf"))
        self.locals = "\n".join(body for _, body in blocks(self.code, "locals"))
        self.queues = self.named(r'resource\s+"aws_sqs_queue"')
        self.variables = self.named("variable")
        self.outputs = self.named("output")
        self.calls = self.named("module")

    def named(self, header):
        return {labels[0]: body for labels, body in blocks(self.code, rf'{header}\s+"(\w+)"')}


def source_of(path, call):
    """The folder a module call in a folder points to, or "" when it is not local."""
    source = argument(call, "source").strip().strip('"')
    return posixpath.normpath(posixpath.join(path, source)) if source.startswith(".") else ""


folders = {MODULE: Folder(MODULE)}
for call in folders[MODULE].calls.values():
    source = source_of(MODULE, call)
    if source and source not in folders:
        folders[source] = Folder(source)


def callers(path):
    """The module's calls to a submodule."""
    return [call for call in folders[MODULE].calls.values() if path != MODULE and source_of(MODULE, call) == path]


def reach(path, expr, seen=None):
    """Yield (folder, text) for an expression and each local, input, and output it leads to."""
    seen = set() if seen is None else seen
    if (path, expr) in seen:
        return
    seen.add((path, expr))
    yield path, expr
    here = folders[path]
    for name in re.findall(r"\blocal\.(\w+)", expr):
        yield from reach(path, argument(here.locals, name), seen)
    for name in re.findall(r"\bvar\.(\w+)", expr):
        for call in callers(path):
            yield from reach(MODULE, argument(call, name), seen)
    for name, output in re.findall(r"\bmodule\.(\w+)(?:\[[^\]]*\])?\.(\w+)", expr):
        source = source_of(path, here.calls.get(name, ""))
        if source in folders:
            yield from reach(source, argument(folders[source].outputs.get(output, ""), "value"), seen)


def queues_in(path, expr, attribute):
    """The queues whose attribute an expression leads to, as (folder, name)."""
    return {
        (where, name)
        for where, text in reach(path, expr)
        for name in re.findall(rf"\baws_sqs_queue\.(\w+)(?:\[[^\]]*\])?\.{attribute}\b", text)
        if name in folders[where].queues
    }


queues = {(path, name): body for path, folder in folders.items() for name, body in folder.queues.items()}
# The redrive may be inline or a separate resource.
redrives = [(path, {(path, name)}, argument(body, "redrive_policy")) for (path, name), body in queues.items()]
for path, folder in folders.items():
    for _, body in blocks(folder.code, r'resource\s+"aws_sqs_queue_redrive_policy"\s+"(\w+)"'):
        redrives.append((path, queues_in(path, argument(body, "queue_url"), "(?:id|url)"), argument(body, "redrive_policy")))
targets = set()
for path, sources, policy in redrives:
    for where, text in reach(path, policy):
        if sources:
            targets |= queues_in(where, argument(text, "deadLetterTargetArn"), "arn") - sources

module = folders[MODULE]
problems = []
if len(queues) < 2:
    problems.append("fewer than two aws_sqs_queue resources")
if not targets:
    problems.append("no redrive policy pointing at the other queue's ARN")
if "create" not in module.variables:
    problems.append('no variable "create"')
gates = [(path, argument(queues[path, name], key)) for path, name in targets for key in ("count", "for_each")]
gates += [(MODULE, argument(call, key)) for path, _ in targets for call in callers(path) for key in ("count", "for_each", "create")]
switches = {name for gate in gates for where, text in reach(*gate) if where == MODULE for name in re.findall(r"\bvar\.(create_\w+)", text)}
if not switches & set(module.variables):
    problems.append("no create_* toggle gates the dead-letter queue")
if any(re.search(r'^\s*provider\s+"', folder.code, re.M) for folder in folders.values()):
    problems.append("provider block in the module")

stack = Folder(".")
if not any(source_of(".", call) == MODULE for call in stack.calls.values()):
    problems.append("the stack does not call the module")
moved = {re.sub(r"\s", "", argument(body, "from")): argument(body, "to") for _, body in blocks(stack.code, "moved")}
for old, wanted in (("dlq_queue", targets), ("main_queue", set(queues) - targets)):
    to = re.search(r"^\s*module\..*\baws_sqs_queue\.(\w+)", moved.get(f"aws_sqs_queue.{old}", ""))
    if not to or to.group(1) not in {name for _, name in wanted}:
        problems.append(f"the stack does not move aws_sqs_queue.{old} to its new address")

tests = read(Path(MODULE, "tests").glob("*.tftest.hcl"))
if not re.search(r'(?m)^\s*run\s+"', tests) or not any(
    argument(body, "create").strip() == "false" for _, body in blocks(tests, "variables")
):
    problems.append("no test run sets create = false")
if not any(
    source_of(p.parent.as_posix(), body) == MODULE
    for p in Path(MODULE, "examples").glob("*/*.tf")
    for _, body in blocks(read([p]), r'module\s+"([^"]+)"')
):
    problems.append("no example calls the module")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
