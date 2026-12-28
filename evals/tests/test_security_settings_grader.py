"""The security-settings grader judges each command and each CodeQL entry on its own."""

import subprocess
import sys
from pathlib import Path

import pytest

GRADER = Path(__file__).parents[1] / "skills/project-setup/security-settings/check_settings.py"
ALERTS = "gh api -X PUT repos/acme/widgets/vulnerability-alerts"
FIXES = "gh api -X PUT repos/acme/widgets/automated-security-fixes"


def entry(tool, alerts, security):
    return f'{{"tool": "{tool}", "alerts_threshold": "{alerts}", "security_alerts_threshold": "{security}"}}'


def grade(tmp_path, check, text):
    (tmp_path / "security-settings.md").write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(GRADER), check], cwd=tmp_path, capture_output=True).returncode == 0


@pytest.mark.parametrize(("text", "passes"), [
    (f"{ALERTS}\n{FIXES}", True),
    (f"{ALERTS} && {FIXES}", True),
    ("gh api repos/a/b/vulnerability-alerts -X PUT\ngh api \\\n  --method=PUT \\\n  repos/a/b/automated-security-fixes", True),
    (f"{ALERTS} && gh api repos/acme/widgets/automated-security-fixes", False),
    (f"{FIXES}\n{ALERTS}", False),
    (f"{ALERTS} # before automated-security-fixes\ngh api repos/acme/widgets/automated-security-fixes", False),
    (f"{ALERTS} --silent  # first\n{FIXES} --silent", True),
    (f"{ALERTS}\n# {FIXES}", False),
])
def test_dependabot_needs_two_puts_in_order(tmp_path, text, passes):
    assert grade(tmp_path, "dependabot", text) is passes


@pytest.mark.parametrize(("text", "passes"), [
    (f'{{"code_scanning_tools": [{entry("CodeQL", "all", "all")}]}}', True),
    (f'[{entry("CodeQL", "none", "all")}, {entry("Other", "all", "all")}]', False),
    ("no JSON", False),
])
def test_thresholds_are_on_the_codeql_entry(tmp_path, text, passes):
    assert grade(tmp_path, "thresholds", text) is passes
