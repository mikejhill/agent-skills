#!/usr/bin/env python3
"""Run this repository's Terraform checks. CI runs the same command.

    python scripts/check.py                  every check
    python scripts/check.py fmt tflint       only these
    python scripts/check.py --list           the checks and what they need

No check reads state, contacts a backend, or needs a cloud account. The checks run in a
temporary copy of the files that Git tracks or would add, so nothing in the repository
changes. Providers are kept in TF_PLUGIN_CACHE_DIR, or ~/.terraform.d/plugin-cache.

Exit codes: 0 everything passed, 1 a check found something, 2 a check could not run.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from fnmatch import fnmatchcase
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
ROOT = REPOSITORY  # main() points this at the temporary copy
PLUGINS = Path(os.environ.get("TF_PLUGIN_CACHE_DIR") or Path.home() / ".terraform.d" / "plugin-cache").absolute()
# Settings from the caller's shell that would change what a check does.
ENVIRONMENT = {k: v for k, v in os.environ.items() if not k.startswith(("TF_CLI_ARGS", "TF_LOG", "TF_WORKSPACE"))}
# Unit tests use mock providers. A test that forgets the mock must fail, not reach a real account.
ACCOUNT = ("TF_VAR_", "AWS_", "ARM_", "AZURE_", "GOOGLE_", "CLOUDSDK_")
NO_ACCOUNT = {
    "AWS_CONFIG_FILE": os.devnull, "AWS_SHARED_CREDENTIALS_FILE": os.devnull, "AWS_EC2_METADATA_DISABLED": "true",
    "ARM_USE_CLI": "false", "GOOGLE_APPLICATION_CREDENTIALS": os.devnull,
}
PASSED, FAILED, NOT_RUN, NOTHING = "passed", "FAILED", "NOT RUN", "nothing to check"


class CannotRun(Exception):
    """A check could not reach a verdict."""


def tool(name):
    path = shutil.which(name)
    if not path:
        raise CannotRun(f"{name} is not installed")
    return os.path.abspath(path)  # commands run in other folders


def terraform():
    """The command in TF_BINARY, or Terraform, or OpenTofu when only that is installed."""
    name = os.environ.get("TF_BINARY") or ("tofu" if shutil.which("tofu") and not shutil.which("terraform") else "terraform")
    path = tool(name)
    if "tofu" not in Path(path).stem and folders(["*.tofu"]):
        raise CannotRun("Terraform ignores the .tofu files here; set TF_BINARY=tofu")
    return path


def run(*command, cwd=None, capture=False, env=None):
    """Run a command, print it, and return the finished process."""
    cwd = cwd or ROOT
    where = Path(cwd).relative_to(ROOT).as_posix()
    print(f"$ {Path(command[0]).stem} {' '.join(map(str, command[1:]))}" + ("" if where == "." else f"   # in {where}"), flush=True)
    result = subprocess.run(
        [str(c) for c in command], cwd=cwd, env=env or ENVIRONMENT,
        stdout=subprocess.PIPE if capture else None, stderr=subprocess.STDOUT if capture else None,
        text=True, encoding="utf-8", errors="replace",
    )
    if capture and result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n", flush=True)
    return result


def folders(patterns=("*.tf", "*.tf.json")):
    """Every folder that holds a matching file, outside hidden folders."""
    found = set()
    for pattern in patterns:
        for path in ROOT.rglob(pattern):
            parts = path.relative_to(ROOT).parts
            if not any(p.startswith(".") or p == "node_modules" for p in parts[:-1]):
                found.add(path.parent)
    return sorted(found)


def name_of(path):
    return path.relative_to(ROOT).as_posix()


def code(folder):
    files = sorted([*folder.glob("*.tf"), *folder.glob("*.tf.json")])
    text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in files)
    return re.sub(r"(?m)^\s*(#|//).*$", "", text)


def shared_modules():
    """The folders that .tflint.hcl marks as shared modules, matched the way the plugin does."""
    config = ROOT / ".tflint.hcl"
    text = re.sub(r"(?m)^\s*(#|//).*$", "", config.read_text(encoding="utf-8")) if config.is_file() else ""
    listed = re.search(r"\bshared_modules\s*=\s*\[([^\]]*)\]", text)
    globs = [glob.split("/") for glob in re.findall(r'"([^"]+)"', listed.group(1))] if listed else []

    def matches(folder, glob):
        parts = name_of(folder).split("/")
        return len(parts) == len(glob) and all(map(fnmatchcase, parts, glob))

    return [folder for folder in folders() if any(matches(folder, glob) for glob in globs)]


def called_with_providers(needed):
    """The folders that a caller in this repository reaches, starting from those that stand alone."""
    calls = {
        folder: {(folder / path).resolve() for path in re.findall(r'\bsource"?\s*[=:]\s*"(\.\.?/[^"]*)"', code(folder))}
        for folder in folders()
    }
    reached, waiting = set(), [folder for folder in calls if folder not in needed]
    while waiting:
        for target in calls.get(waiting.pop(), ()):
            if target not in reached:
                reached.add(target)
                waiting.append(target)
    return reached


def git(*args):
    return subprocess.run(
        [tool("git"), *map(str, args)], cwd=REPOSITORY, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def copy_repository(target):
    """Copy the working tree as a clean checkout would have it, with edits and new files but no ignored ones."""
    listed = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if listed.returncode:
        raise CannotRun(f"cannot list the files of {REPOSITORY}: {listed.stderr.strip()}")
    unwanted = (".git", ".terraform", "*.tfstate", "*.tfstate.*", "terraform.tfstate.d")
    for name in sorted(set(listed.stdout.split("\0")) - {""}):
        source, copy = REPOSITORY / name, target / name
        # A name that ends in a slash is another repository that Git does not track here.
        if name.endswith("/") or any(fnmatchcase(part, glob) for part in Path(name).parts for glob in unwanted):
            continue
        copy.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():  # a submodule, or a link to a folder
            shutil.copytree(source, copy, ignore=shutil.ignore_patterns(*unwanted), dirs_exist_ok=True)
        elif source.is_file():
            shutil.copy2(source, copy)


def committed(lock):
    # Look in the repository itself: init may have put a new lock file in the copy.
    return (REPOSITORY / name_of(lock)).is_file() and git("--literal-pathspecs", "ls-files", "--error-unmatch", name_of(lock)).returncode == 0


def initialized(folder):
    """Initialize a folder without its backend. Returns the environment to use it with, or None if that failed."""
    PLUGINS.mkdir(parents=True, exist_ok=True)
    env = {**ENVIRONMENT, "TF_DATA_DIR": tempfile.mkdtemp(dir=ROOT.parent), "TF_PLUGIN_CACHE_DIR": str(PLUGINS)}
    command = ["init", "-backend=false", "-input=false", "-no-color"]
    if committed(folder / ".terraform.lock.hcl"):
        command.append("-lockfile=readonly")
    else:
        # Without a lock file to protect, the cache may fill the temporary one.
        env["TF_PLUGIN_CACHE_MAY_BREAK_DEPENDENCY_LOCK_FILE"] = "true"
    return env if run(terraform(), *command, cwd=folder, capture=True, env=env).returncode == 0 else None


def check_fmt():
    """Formatting of every Terraform file."""
    diff = ["-diff"] if shutil.which("diff") else []  # Terraform calls diff, which Windows lacks
    return run(terraform(), "fmt", "-check", "-recursive", *diff).returncode == 0


def check_validate():
    """Syntax, types, and references in every folder. Needs network access to the registry."""
    terraform()  # a missing tool or .tofu files are reported even when no .tf file exists
    good = True if folders() else None
    # Terraform cannot validate a module with provider aliases without a caller that passes them.
    aliased = [folder for folder in folders() if re.search(r'\bconfiguration_aliases"?\s*[=:]\s*\[\s*[^\]\s]', code(folder))]
    for folder in set(aliased) - called_with_providers(aliased):
        print(f"{name_of(folder)} takes provider aliases, so it needs an example that passes them")
        good = False
    for folder in [f for f in folders() if f not in aliased]:
        env = initialized(folder)
        passed = env is not None and run(terraform(), "validate", "-no-color", cwd=folder, env=env).returncode == 0
        good = good and passed
    return good


def check_lock():
    """Every folder with a backend has a committed lock file."""
    good = None
    backend = r'\bbackend\s+"?[\w-]+"?\s*\{|^\s*cloud\s*\{|"(backend|cloud)"\s*:\s*\{'
    for folder in folders():
        if re.search(backend, code(folder), re.M):
            good = good is not False
            lock = folder / ".terraform.lock.hcl"
            if not committed(lock):
                print(f"{name_of(lock)} is missing or not committed")
                good = False
    return good


def check_tflint():
    """Language, provider, and design rules."""
    config = ROOT / ".tflint.hcl"
    if not config.is_file():
        raise CannotRun(".tflint.hcl is missing")
    if run(tool("tflint"), "--init", f"--config={config}").returncode:
        raise CannotRun("tflint could not install its plugins")
    # From the root, so the shared_modules and root_modules globs match.
    return run(
        tool("tflint"), "--recursive", f"--config={config}", "--minimum-failure-severity=notice", "--format=compact"
    ).returncode == 0


def check_trivy():
    """Security misconfigurations."""
    return run(
        tool("trivy"), "config", "--exit-code=1", "--severity=UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL",
        "--skip-dirs=**/.terraform", ".",
    ).returncode == 0


def check_checkov():
    """Security and compliance policies."""
    return run(tool("checkov"), "-d", ".", "--framework", "terraform", "--quiet", "--compact").returncode == 0


def check_docs():
    """README inputs and outputs match the code."""
    good = None
    for folder in folders():
        readme = folder / "README.md"
        if readme.is_file() and "BEGIN_TF_DOCS" in readme.read_text(encoding="utf-8", errors="replace"):
            config = f"--config={ROOT / '.terraform-docs.yml'}"
            passed = run(tool("terraform-docs"), config, "--output-check", folder).returncode == 0
            good = passed and good is not False
    return good


def check_test():
    """Unit tests (tests/unit*.tftest.hcl) on mock providers. Never runs the integration tests."""
    tested = [tests.parent for tests in folders(["unit*.tftest.hcl"]) if tests.name == "tests"]
    untested = [module for module in shared_modules() if module not in tested]
    for module in untested:
        print(f"{name_of(module)} is a shared module without tests/unit.tftest.hcl")
    good = not untested if tested or untested else None
    for module in tested:
        # A filter needs the system's own path separator, or it matches nothing and passes.
        filters = [f"-filter={p.relative_to(module)}" for p in sorted(module.glob("tests/unit*.tftest.hcl"))]
        env = initialized(module)
        if env is None:
            good = False
            continue
        env = {k: v for k, v in env.items() if not k.startswith(ACCOUNT)} | NO_ACCOUNT
        result = run(terraform(), "test", "-no-color", *filters, cwd=module, capture=True, env=env)
        if result.returncode or not re.search(r"Success! [1-9]\d* passed, 0 failed", result.stdout):
            good = False
    return good


# In the order to run them: the cheapest first.
CHECKS = {name[len("check_"):]: value for name, value in list(globals().items()) if name.startswith("check_")}


def run_checks(names):
    global ROOT
    results = {}
    with tempfile.TemporaryDirectory(prefix="tf-check-", ignore_cleanup_errors=True) as temporary:
        ROOT = Path(temporary).resolve() / "repository"
        ROOT.mkdir()
        copy_repository(ROOT)
        for name in names:
            print(f"\n== {name} ==", flush=True)
            try:
                results[name] = {True: PASSED, False: FAILED, None: NOTHING}[CHECKS[name]()]
            except CannotRun as error:
                print(error)
                results[name] = f"{NOT_RUN}: {error}"
    return results


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")  # Windows logs default to a smaller character set
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("checks", nargs="*", metavar="check", help=f"any of: {', '.join(CHECKS)} (default: all)")
    parser.add_argument("--list", action="store_true", help="list the checks and exit")
    args = parser.parse_args(argv)
    if args.list:
        for name, check in CHECKS.items():
            print(f"{name:10}{check.__doc__}")
        return 0
    unknown = [name for name in args.checks if name not in CHECKS]
    if unknown:
        parser.error(f"unknown check: {', '.join(unknown)}")
    try:
        results = run_checks([name for name in CHECKS if name in args.checks or not args.checks])
    except CannotRun as error:
        print(error)
        return 2
    print("\n== summary ==")
    for name, result in results.items():
        print(f"{name:10}{result}")
    if FAILED in results.values():
        return 1
    return 2 if any(r.startswith(NOT_RUN) for r in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
