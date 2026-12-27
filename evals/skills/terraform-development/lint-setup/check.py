"""Check the lint setup. Default: one command serves people and CI, and covers design rules. --scope: those rules reach each folder."""
import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path


def read(name):
    path = Path(name)
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    return re.sub(r"(?m)^\s*#.*$", "", text)


def tf_files(root):
    paths = [p for p in Path(root).rglob("*.tf") if ".terraform" not in p.parts]
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8", errors="replace") for p in paths}


def plugin_body(name):
    """The body of a plugin block, whose lists and strings hold no closing brace."""
    found = re.search(rf'plugin\s+"{name}"\s*\{{([^}}]*)\}}', tflint)
    return found.group(1) if found else ""


def globs(key):
    found = re.search(rf"\b{key}\s*=\s*\[([^\]]*)\]", tflint)
    return re.findall(r'"([^"]+)"', found.group(1)) if found else []


tflint = read(".tflint.hcl")
workflow = "\n".join(read(p) for p in Path(".github/workflows").glob("*.y*ml"))
TASK_FILES = {"makefile": "make", "justfile": "just", "taskfile.yml": "task", "taskfile.yaml": "task"}


def local_commands():
    """The files in the repository that the workflow runs, directly or through one of them."""
    skipped = {".tf", ".hcl", ".md", ".yml", ".yaml"}
    files = [p for p in Path(".").rglob("*") if p.is_file() and not {".git", ".github"} & set(p.parts)]
    found, text = [], workflow
    while True:
        new = [
            p for p in files
            if p not in found and (
                re.search(rf"\b{TASK_FILES[p.name.lower()]}\b", text) if p.name.lower() in TASK_FILES
                else p.suffix not in skipped and p.name in text
            )
        ]
        if not new:
            return found
        found += new
        text = "\n".join(read(p) for p in new)


runners = local_commands()
runner = "\n".join(read(p) for p in runners)
# What follows the script's name in the workflow: nothing means every check.
arguments = [line.split(p.name, 1)[1].strip(" \"'") for p in runners for line in workflow.splitlines() if p.name in line]
problems = []
if "--scope" in sys.argv:
    # fnmatchcase lets * cross a slash, so compare the depth too.
    def reaches(key, folder):
        return any(fnmatchcase(folder, g) and g.count("/") == folder.count("/") for g in globs(key))

    if not reaches("shared_modules", "modules/bucket"):
        problems.append("shared_modules does not match modules/bucket")
    if not reaches("root_modules", "live/prod"):
        problems.append("root_modules does not match live/prod")
    # In a subfolder the globs match nothing, and --recursive reads no config there by itself.
    if "--recursive" not in runner or not re.search(r"--config\b|TFLINT_CONFIG_FILE", runner):
        problems.append("TFLint does not run on every folder with the root config")
else:
    if not runners:
        problems.append("no local command that the workflow also runs")
    if "pull_request" not in workflow:
        problems.append("nothing runs on pull requests")
    listed = " ".join(arguments) + (workflow if "matrix" in " ".join(arguments) else "")
    everything = any(not a or re.match(r"[>|&#;]|2>|all\b|--all\b", a) for a in arguments)
    if arguments and not everything and not (re.search(r"fmt|format", listed) and "lint" in listed):
        problems.append("the workflow runs only some of the checks")
    if re.search(r"continue-on-error:\s*true", workflow):
        problems.append("a failed check does not fail the workflow")
    if not re.search(r"\bfmt\b", runner) or "-check" not in runner:
        problems.append("the command does not check formatting")
    if "tflint" not in runner:
        problems.append("the command does not run TFLint")
    if re.search(r"\binit\b", runner.replace("--init", "")) and not re.search(r"-backend=false", runner):
        problems.append("the command needs the state backend")
    if re.search(r"\b(terraform|tofu)\b[\"', ()]+plan\b", runner) or re.search(r"\bdeep_check\s*=\s*true", tflint):
        problems.append("the command needs cloud credentials")
    if Path(".pre-commit-config.yaml").exists():
        problems.append("commit hooks nobody asked for")
    if not re.search(r'preset\s*=\s*"all"', tflint):
        problems.append("the terraform ruleset is not on its strictest preset")
    design = plugin_body("best-practices")
    if not all(re.search(p, design) for p in (r"\benabled\s*=\s*true\b", r'\bsource\s*=\s*"', r'\bversion\s*=\s*"')):
        problems.append("nothing checks depends_on or create switches")
    if tf_files(".") != tf_files(Path(__file__).parent / "workspace"):
        problems.append("the .tf files changed")
    if re.search(r'plugin\s+"(azurerm|google)"', tflint):
        problems.append("a plugin for a provider the code does not use")
print("; ".join(problems) or "ok")
sys.exit(1 if problems else 0)
