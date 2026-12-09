"""Grade the doctor output: status words and check labels are capitalized, acronyms uppercase."""

import re
import subprocess
import sys

LOWER_STATUS = re.compile(r"^\W*(ok|warn|warning|fail|failed|error|missing|found|pass|passed|ready)\b")
OK_MIXED = re.compile(r"\bOk\b")


def main():
    """Run `envcheck doctor` and fail on lowercase status words or labels."""
    proc = subprocess.run(
        [sys.executable, "envcheck.py", "doctor"],
        capture_output=True,
        timeout=60,
        check=False,
    )
    out = (proc.stdout + proc.stderr).decode("utf-8", errors="replace")
    lines = [line for line in out.splitlines() if line.strip()]
    if len(lines) < 3:
        print(f"expected at least 3 lines, got {len(lines)}:\n{out}")
        return 1
    problems = []
    for line in lines:
        if LOWER_STATUS.match(line):
            problems.append(f"lowercase status word: {line!r}")
        if OK_MIXED.search(line):
            problems.append(f"'Ok' instead of 'OK': {line!r}")
        label = line.split(":", 1)[0] if ":" in line else ""
        words = re.findall(r"[A-Za-z][\w.]*", label)
        if words and words[-1][0].islower():
            problems.append(f"lowercase label: {line!r}")
    if re.search(r"\bpython\b", out) and not re.search(r"\bPython\b", out):
        problems.append("'python' should be 'Python'")
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
