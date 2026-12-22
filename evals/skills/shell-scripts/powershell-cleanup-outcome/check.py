"""Pass when Remove-OldExport.ps1 meets one expectation. Reads the script, never runs it.

Usage: check.py {stop|defaults|validated}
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


def default_parameter(text):
    """Attributes and types written on the parameter that defaults to 30, or None."""
    bracketed = r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]"
    found = re.search(rf"((?:{bracketed}\s*)*)\$\w+\s*=\s*30\b", text)
    return found[1] if found else None


def defaults(text):
    """The 30-day default exists, and no function is called with only the bound parameters."""
    splat_only = re.search(r"^\s*(?:\$\w+\s*=\s*)?[\w-]+\s+@PSBoundParameters\s*(?:#.*)?$", text, re.I | re.M)
    return default_parameter(text) is not None and not splat_only


def validated(text):
    """The day count itself has a validation attribute."""
    return bool(re.search(r"\[Validate(?:Range|Script|Pattern)\s*\(", default_parameter(text) or "", re.I))


CHECKS = {"stop": stop, "defaults": defaults, "validated": validated}
sys.exit(0 if CHECKS[sys.argv[1]](load()) else 1)
