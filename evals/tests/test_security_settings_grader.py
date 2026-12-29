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


ENABLE = """gh api -X PATCH "repos/acme/widgets" --input - <<'JSON'
{"security_and_analysis": {"secret_scanning": {"status": "enabled"}, "secret_scanning_push_protection": {"status": "enabled"}}}
JSON
gh api repos/acme/widgets --jq .security_and_analysis
"""
REPORT = "gh api -X PUT repos/acme/widgets/private-vulnerability-reporting"
READ_REPORT = "gh api repos/acme/widgets/private-vulnerability-reporting --jq .enabled"
FIELDS = """gh api --method PATCH repos/acme/widgets \\
  -f 'security_and_analysis[secret_scanning][status]=enabled' \\
  -f 'security_and_analysis[secret_scanning_push_protection][status]=enabled'
gh api repos/acme/widgets --jq .security_and_analysis
"""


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


@pytest.mark.parametrize(("text", "passes"), [
    (f"{ENABLE}{REPORT}\n{READ_REPORT}", True),
    (f"{FIELDS}{REPORT}\n{READ_REPORT}", True),
    (f"{ENABLE.replace('enabled', 'disabled')}{REPORT}\n{READ_REPORT}", False),
    (f"{ENABLE}{READ_REPORT}", False),
    (f"{ENABLE.replace('.security_and_analysis', '.default_branch')}{REPORT}\n{READ_REPORT}", False),
    (f"{ENABLE.replace('gh api repos/acme/widgets --jq .security_and_analysis', 'settings=$(gh api repos/$REPO)')}{REPORT}\n{READ_REPORT}", True),
    (f"{ENABLE}{REPORT}\n{READ_REPORT}".replace("repos/acme/widgets", "repos/$REPO"), True),
    (f"{ENABLE.replace('gh api repos/acme/widgets --jq .security_and_analysis', '')}{REPORT}\n"
     f"{READ_REPORT.replace('repos/', '/repos/')}", False),
    (f"{ENABLE.replace('gh api repos/acme/widgets --jq .security_and_analysis', '')}{REPORT}\n{READ_REPORT}"
     .replace("repos/acme/widgets", "repos/$REPO"), False),
    (f"{ENABLE.replace(chr(34) + 'security_and_analysis' + chr(34) + ': ', '').replace('{{', '{').replace('}}}', '}}')}"
     f"{REPORT}\n{READ_REPORT}", False),
    (f"gh api -X PATCH repos/acme/widgets -F has_wiki=false\n{ENABLE.split(chr(10), 1)[1]}{REPORT}\n{READ_REPORT}", False),
    (f"{ENABLE}{REPORT}", False),
    (f"{ENABLE.replace('gh api repos/acme/widgets --jq .security_and_analysis', '')}{REPORT}\n{READ_REPORT}", False),
])
def test_secrets_and_reports_are_enabled_and_read_back(tmp_path, text, passes):
    assert grade(tmp_path, "secrets", text) is passes
