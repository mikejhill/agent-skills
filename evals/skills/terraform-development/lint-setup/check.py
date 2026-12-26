"""Check the lint setup. Default: the hooks exist and a tool covers design rules. --scope: those rules reach each folder."""
import re
import sys
from fnmatch import fnmatch
from pathlib import Path


def read(name):
    path = Path(name)
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    return re.sub(r"(?m)^\s*#.*$", "", text)


def globs(key):
    found = re.search(rf"\b{key}\s*=\s*\[([^\]]*)\]", tflint)
    return re.findall(r'"([^"]+)"', found.group(1)) if found else []


tflint, hooks = read(".tflint.hcl"), read(".pre-commit-config.yaml")
problems = []
if "--scope" in sys.argv:
    # fnmatch lets * cross a slash, so compare the depth too.
    def reaches(key, folder):
        return any(fnmatch(folder, g) and g.count("/") == folder.count("/") for g in globs(key))

    if not reaches("shared_modules", "modules/bucket"):
        problems.append("shared_modules does not match modules/bucket")
    if not reaches("root_modules", "live/prod"):
        problems.append("root_modules does not match live/prod")
    # The stock hook changes into each folder, where the globs match nothing.
    if "terraform_tflint" in hooks and "--delegate-chdir" not in hooks:
        problems.append("the TFLint hook does not run from the repository root")
else:
    if not re.search(r"terraform_fmt|(terraform|tofu) fmt", hooks):
        problems.append("no format hook")
    if "tflint" not in hooks:
        problems.append("no TFLint hook")
    if not re.search(r'preset\s*=\s*"all"', tflint):
        problems.append("the terraform ruleset is not on its strictest preset")
    if not re.search(r'plugin\s+"best-practices"', tflint):
        problems.append("nothing checks depends_on or create switches")
    if re.search(r'plugin\s+"(azurerm|google)"', tflint):
        problems.append("a plugin for a provider the code does not use")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
