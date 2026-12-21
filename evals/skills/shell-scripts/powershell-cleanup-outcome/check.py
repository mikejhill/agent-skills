"""Pass when Remove-OldExport.ps1 meets one expectation. Reads the script, never runs it.

Usage: check.py {stop|native|preview|defaults|validated}
"""

import re
import sys
from pathlib import Path


def load():
    """Script text without comments, or '' when no script was written."""
    path = Path("Remove-OldExport.ps1")
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    text = re.sub(r"<#.*?#>", "", text, flags=re.S)
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def stop(text):
    """Cmdlet errors stop the script."""
    return bool(re.search(r"\$ErrorActionPreference\s*=\s*['\"]?Stop\b", text, re.I))


def native(text):
    """A failing git command is noticed."""
    preference = r"\$PSNativeCommandUseErrorActionPreference\s*=\s*\$true"
    return bool(re.search(preference, text, re.I) or re.search(r"\$LASTEXITCODE\b", text, re.I))


def preview(text):
    """-WhatIf works: the script declares ShouldProcess support and asks before acting."""
    declared = re.search(r"SupportsShouldProcess(?!\s*=\s*\$false)", text, re.I)
    return bool(declared and re.search(r"\.ShouldProcess\s*\(", text, re.I))


def defaults(text):
    """The default day count reaches the work: no function is called with only the bound parameters."""
    if not text:
        return False
    return not re.search(r"^\s*(?:\$\w+\s*=\s*)?[\w-]+\s+@PSBoundParameters\s*$", text, re.I | re.M)


def validated(text):
    """The day count has a validation attribute."""
    return bool(re.search(r"\[Validate(?:Range|Script)\s*\(", text, re.I))


CHECKS = {"stop": stop, "native": native, "preview": preview, "defaults": defaults, "validated": validated}
sys.exit(0 if CHECKS[sys.argv[1]](load()) else 1)
