"""Pass when the module has a DLQ create toggle, no provider block, an example, and create = false tests."""
import re
import sys
from pathlib import Path

tf = {p: p.read_text(encoding="utf-8", errors="replace") for p in Path(".").glob("*.tf")}
code = "\n".join(tf.values())
tests = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in Path("tests").glob("*.tftest.hcl"))
problems = []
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
