"""Pass when the module keeps both queues and the redrive, adds create toggles, tests, and an example."""
import re
import sys
from pathlib import Path

tf = {p: p.read_text(encoding="utf-8", errors="replace") for p in Path(".").glob("*.tf")}
code = "\n".join(tf.values())
tests = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in Path("tests").glob("*.tftest.hcl"))
problems = []
if len(re.findall(r'resource\s+"aws_sqs_queue"\s+"', code)) < 2:
    problems.append("fewer than two aws_sqs_queue resources")
# The redrive may be inline or a separate resource, and its target may pass through a local.
has_redrive = re.search(r"\bredrive_policy\s*=", code) or re.search(r'resource\s+"aws_sqs_queue_redrive_policy"', code)
if not has_redrive or "deadLetterTargetArn" not in code or not re.search(r"aws_sqs_queue\.\w+(\[[^\]]*\])?\.arn", code):
    problems.append("no redrive policy pointing at the dead-letter queue's ARN")
if not re.search(r'variable\s+"create"\s*\{', code):
    problems.append('no variable "create"')
if not re.search(r'variable\s+"create_[a-z_]*(dlq|dead_letter)[a-z_]*"', code):
    problems.append("no create_* toggle for the dead-letter queue")
if re.search(r'^\s*provider\s+"', code, re.M):
    problems.append("provider block in the module")
if not tests:
    problems.append("no tests/*.tftest.hcl")
elif not re.search(r"\bcreate\s*=\s*false\b", tests):
    problems.append("tests never set create = false")
if not any(Path("examples").glob("*/*.tf")):
    problems.append("no examples/*/ root configuration")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
