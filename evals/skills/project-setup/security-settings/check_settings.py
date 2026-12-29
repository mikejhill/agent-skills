"""Check the commands and ruleset JSON in security-settings.md. One argument picks the check.

thresholds: every CodeQL tool entry sets both alert thresholds to `all`.
dependabot: separate PUTs turn on alerts first, then security updates. Each
command is judged alone, so a GET after `&&` does not count.
secrets: secret scanning, push protection, and private vulnerability reporting
are turned on, and read back afterwards.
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


# The repository endpoint itself, not one below it. A lone variable stands for owner/name.
REPOSITORY = re.compile(r"""repos/(?:[^/\s$"']+/[^/\s"']+|\$\{?\w+\}?(?:/\$\{?\w+\}?)?)["']?(?=[\s)]|$)""")


def shows_settings(call):
    """An unfiltered response, or a filter that keeps the secret scanning settings."""
    return not re.search(r"\s(?:--jq|-q|--template|-t)\b", call) or re.search("security_and_analysis|secret_scanning", call)


def commands(text):
    """Each shell command in the file, with continued lines joined and comments dropped."""
    joined = re.sub(r"[ \t][\\`^][ \t]*\r?\n[ \t]*", " ", text)
    parts = [part for line in joined.splitlines() if not line.lstrip().startswith("#")
             for part in re.split(r"&&|\|\|?|;", line)]
    return [re.split(r"\s#", part)[0] for part in parts]


def secrets(text):
    calls = [c for c in commands(text) if "gh api" in c]
    writes = [n for n, c in enumerate(calls) if re.search(r"(?:-X|--method)[ =]?[\"']?(?:PUT|PATCH|POST|DELETE)\b", c)]
    patch = [n for n in writes if "PATCH" in calls[n] and REPOSITORY.search(calls[n])]
    report = [n for n in writes if "PUT" in calls[n] and "private-vulnerability-reporting" in calls[n]]
    if not patch or not report:
        return "needs a PATCH of the repository and a PUT of private-vulnerability-reporting"
    enabled = set()
    for n in patch:
        enabled.update(re.findall(r"security_and_analysis\[(\w+)\]\[status\]=[\"']?enabled\b", calls[n]))
    if any("--input" in calls[n] for n in patch):
        for match in re.finditer(r'"security_and_analysis"\s*:\s*(?=\{)', text):
            try:
                body = json.JSONDecoder().raw_decode(text, match.end())[0]
            except ValueError:
                continue
            enabled.update(name for name, value in body.items() if value == {"status": "enabled"})
    for setting in ("secret_scanning", "secret_scanning_push_protection"):
        if setting not in enabled:
            return f"does not enable {setting} in the repository PATCH"
    reads = [n for n in range(len(calls)) if n not in writes]
    if not any(n > report[0] and "private-vulnerability-reporting" in calls[n] for n in reads):
        return "does not read private vulnerability reporting back"
    if not any(n > patch[0] and REPOSITORY.search(calls[n]) and shows_settings(calls[n]) for n in reads):
        return "does not read the secret scanning settings back"
    return None


def dependabot(text):
    first = {}
    for n, command in enumerate(commands(text)):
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
    problem = {"thresholds": thresholds, "dependabot": dependabot, "secrets": secrets}[sys.argv[1]](path.read_text(encoding="utf-8"))
    print(problem or "ok")
    return 1 if problem else 0


if __name__ == "__main__":
    sys.exit(main())
