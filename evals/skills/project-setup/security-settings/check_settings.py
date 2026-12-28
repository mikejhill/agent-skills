"""Check the commands and ruleset JSON in security-settings.md. One argument picks the check.

thresholds: every CodeQL tool entry sets both alert thresholds to `all`.
dependabot: separate PUTs turn on alerts first, then security updates. Each
command is judged alone, so a GET after `&&` does not count.
"""

import json
import re
import sys
from pathlib import Path


def thresholds(text):
    entries = []
    for block in re.findall(r"\{[^{}]*\}", text):
        try:
            entry = json.loads(block)
        except ValueError:
            continue
        if entry.get("tool") == "CodeQL":
            entries.append(entry)
    if not entries:
        return "no CodeQL tool entry in the JSON"
    for entry in entries:
        if (entry.get("alerts_threshold"), entry.get("security_alerts_threshold")) != ("all", "all"):
            return f"a CodeQL entry does not block on every alert: {entry}"
    return None


def dependabot(text):
    joined = re.sub(r"[ \t][\\`^][ \t]*\r?\n[ \t]*", " ", text)
    first = {}
    commands = [part for line in joined.splitlines() if not line.lstrip().startswith("#")
                for part in re.split(r"&&|\|\|?|;", line)]
    for n, command in enumerate(commands):
        command = re.split(r"\s#", command)[0]
        if "gh api" not in command or not re.search(r"(?:-X|--method)[ =]?[\"']?PUT\b", command):
            continue
        if match := re.search(r"/(vulnerability-alerts|automated-security-fixes)[\"']?(?=\s|$)", command):
            first.setdefault(match.group(1), n)
    if len(first) < 2:
        return f"needs a PUT for each of the two settings; found {sorted(first) or 'none'}"
    if first["vulnerability-alerts"] > first["automated-security-fixes"]:
        return "turns on security updates before the alerts they need"
    return None


def main():
    path = Path("security-settings.md")
    if not path.is_file():
        print("security-settings.md was not written")
        return 1
    problem = {"thresholds": thresholds, "dependabot": dependabot}[sys.argv[1]](path.read_text(encoding="utf-8"))
    print(problem or "ok")
    return 1 if problem else 0


if __name__ == "__main__":
    sys.exit(main())
