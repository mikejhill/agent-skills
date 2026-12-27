"""Pass when the module has no design findings from the best-practices TFLint plugin.

Exit 75 means no verdict: TFLint is missing, or the plugin could not be installed.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CONFIG = """
plugin "terraform" {
  enabled = false
}

plugin "best-practices" {
  enabled        = true
  version        = "0.2.0"
  source         = "github.com/mikejhill/tflint-ruleset-best-practices"
  signature      = "attestation"
  shared_modules = ["."]
}
"""

tflint = shutil.which("tflint")
if not tflint:
    print("tflint is not installed")
    sys.exit(75)


def run(cwd, *args):
    return subprocess.run(
        [tflint, *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=90,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


# Lint a copy with this file's config, so a .tflint.hcl the agent wrote has no effect.
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    for path in [*Path(".").glob("*.tf"), *Path("modules").glob("*/*.tf"), Path("README.md")]:
        if path.is_file():
            Path(tmp, path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, Path(tmp, path))
    Path(tmp, ".tflint.hcl").write_text(CONFIG, encoding="utf-8")
    try:
        init = run(tmp, "--init")
        if init.returncode:
            print("tflint --init failed:", init.stderr[-500:])
            sys.exit(75)
        result = run(tmp, "--format=json", "--force")
    except subprocess.TimeoutExpired:
        print("tflint timed out")
        sys.exit(75)

try:
    report = json.loads(result.stdout)
except json.JSONDecodeError:
    print("tflint gave no report:", result.stderr[-500:])
    sys.exit(75)
found = [f"{i['range']['filename']}:{i['range']['start']['line']} {i['rule']['name']}" for i in report["issues"]]
found += [f"error: {e.get('message', '')[:200]}" for e in report["errors"]]
print("\n".join(found) or "ok")
sys.exit(1 if found else 0)
