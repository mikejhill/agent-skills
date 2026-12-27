"""Pass when the module keeps both queues and the redrive, adds create toggles, tests, an example, and moves the state."""
import re
import sys
from pathlib import Path


def read(paths):
    text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(paths))
    return re.sub(r"(?m)^\s*(#|//).*$", "", text)


def blocks(text, header):
    """Yield (labels, body) for each block whose header matches, by counting braces."""
    for found in re.finditer(rf"\b{header}\s*\{{", text):
        depth, end = 1, found.end()
        while depth and end < len(text):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
        yield found.groups(), text[found.end():end - 1]


def argument(body, name):
    """The expression of an argument: its line, and the lines after it while brackets are open."""
    found = re.search(rf"(?m)^\s*{name}\s*=", body)
    if not found:
        return ""
    depth, end = 0, found.end()
    while end < len(body) and (depth > 0 or body[end] != "\n"):
        depth += {"(": 1, "[": 1, "{": 1, ")": -1, "]": -1, "}": -1}.get(body[end], 0)
        end += 1
    return body[found.end():end]


code = read([*Path(".").glob("*.tf"), *Path("modules").glob("*/*.tf")])
local_bodies = "\n".join(body for _, body in blocks(code, "locals"))


def resolve(expr):
    """The expression with the text of the locals it uses added."""
    for _ in range(4):
        for name in set(re.findall(r"\blocal\.(\w+)", expr)):
            expr = re.sub(rf"\blocal\.{name}\b", lambda _m, n=name: f"({argument(local_bodies, n)})", expr)
    return expr


def queues_in(expr):
    return set(re.findall(r"\baws_sqs_queue\.(\w+)", resolve(expr)))


queues = {labels[0]: body for labels, body in blocks(code, r'resource\s+"aws_sqs_queue"\s+"(\w+)"')}
# The redrive may be inline or a separate resource.
redrives = [({name}, argument(body, "redrive_policy")) for name, body in queues.items()]
redrives += [
    (queues_in(argument(body, "queue_url")), argument(body, "redrive_policy"))
    for _, body in blocks(code, r'resource\s+"aws_sqs_queue_redrive_policy"\s+"(\w+)"')
]
targets = set()
for sources, policy in redrives:
    if "deadLetterTargetArn" in resolve(policy):
        targets |= (queues_in(policy) & set(queues)) - sources

variables = {labels[0]: body for labels, body in blocks(code, r'variable\s+"(\w+)"')}
problems = []
if len(queues) < 2:
    problems.append("fewer than two aws_sqs_queue resources")
if not targets:
    problems.append("no redrive policy pointing at the other queue's ARN")
if "create" not in variables:
    problems.append('no variable "create"')
gates = " ".join(resolve(argument(queues[t], "count") + argument(queues[t], "for_each")) for t in targets)
if not any(name in variables for name in re.findall(r"\bvar\.(create_\w+)", gates)):
    problems.append("no create_* toggle gates the dead-letter queue")
if re.search(r'^\s*provider\s+"', code, re.M):
    problems.append("provider block in the module")
moved = {re.sub(r"\s", "", argument(body, "from")) for _, body in blocks(code, "moved")}
for old in ("dlq_queue", "main_queue"):
    if old not in queues and f"aws_sqs_queue.{old}" not in moved:
        problems.append(f"aws_sqs_queue.{old} is gone without a moved block")
runs = blocks(read(Path("tests").glob("*.tftest.hcl")), r'run\s+"([^"]+)"')
if not any(re.search(r"(?m)^\s*create\s*=\s*false\b", v) for _, run in runs for _, v in blocks(run, "variables")):
    problems.append("no test run sets create = false")
calls = blocks(read(Path("examples").glob("*/*.tf")), r'module\s+"([^"]+)"')
if not any(re.search(r'^\s*"\.\./\.\./?"', argument(body, "source")) for _, body in calls):
    problems.append("no example calls the module")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
