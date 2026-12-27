#!/usr/bin/env python3
"""Run this repository's Terraform checks. CI runs the same command.

    python scripts/check.py                  every check
    python scripts/check.py fmt tflint       only these
    python scripts/check.py --list           the checks and what they need

No check reads state, contacts a backend, or needs a cloud account. The first run downloads
providers and plugins; they are kept in .terraform/check at the repository root. Nothing
is formatted or rewritten, and the folders' own .terraform is left alone.

Exit codes: 0 everything passed, 1 a check found something, 2 a check could not run.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".terraform" / "check"
PASSED, FAILED, NOT_RUN, NOTHING = "passed", "FAILED", "NOT RUN", "nothing to check"


class CannotRun(Exception):
    """A check could not reach a verdict."""


def tool(name):
    path = shutil.which(name)
    if not path:
        raise CannotRun(f"{name} is not installed")
    return path


def terraform():
    """Terraform, or OpenTofu when TF_BINARY names it or it is the only one installed."""
    name = os.environ.get("TF_BINARY") or ("terraform" if shutil.which("terraform") else "tofu")
    return tool(name) if shutil.which(name) else tool("terraform")


def run(*command, cwd=ROOT, capture=False, **env):
    """Run a command, print it, and return the finished process."""
    where = Path(cwd).relative_to(ROOT).as_posix()
    print(f"$ {Path(command[0]).stem} {' '.join(map(str, command[1:]))}" + ("" if where == "." else f"   # in {where}"), flush=True)
    result = subprocess.run(
        [str(c) for c in command], cwd=cwd, env={**os.environ, **env},
        stdout=subprocess.PIPE if capture else None, stderr=subprocess.STDOUT if capture else None,
        text=True, encoding="utf-8", errors="replace",
    )
    if capture and result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n", flush=True)
    return result


def folders(pattern="*.tf"):
    """Every folder that holds a matching file, outside hidden folders."""
    found = set()
    for path in ROOT.rglob(pattern):
        parts = path.relative_to(ROOT).parts
        if not any(p.startswith(".") or p == "node_modules" for p in parts[:-1]):
            found.add(path.parent)
    return sorted(found)


def code(folder):
    text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(folder.glob("*.tf")))
    return re.sub(r"(?m)^\s*(#|//).*$", "", text)


def shared_modules():
    """The folders that .tflint.hcl marks as shared modules."""
    config = ROOT / ".tflint.hcl"
    text = re.sub(r"(?m)^\s*(#|//).*$", "", config.read_text(encoding="utf-8")) if config.is_file() else ""
    listed = re.search(r"\bshared_modules\s*=\s*\[([^\]]*)\]", text)
    globs = re.findall(r'"([^"]+)"', listed.group(1)) if listed else []
    matched = {path for glob in globs for path in ([ROOT] if glob == "." else ROOT.glob(glob))}
    return [folder for folder in folders() if folder in matched]


def git(*args):
    return subprocess.run([tool("git"), *map(str, args)], cwd=ROOT, capture_output=True, text=True)


@contextmanager
def initialized(folder):
    """Initialize a folder without its backend. Gives the environment to use it with, or None if that failed.

    Terraform needs the lock file until the last command, so a lock file that is not committed is put back after it.
    """
    env = {"TF_DATA_DIR": str(CACHE / "data" / (folder.relative_to(ROOT).as_posix().replace("/", "__") or "root"))}
    if "TF_PLUGIN_CACHE_DIR" not in os.environ:
        plugins = CACHE / "plugins"
        plugins.mkdir(parents=True, exist_ok=True)
        env["TF_PLUGIN_CACHE_DIR"] = str(plugins)
    lock = folder / ".terraform.lock.hcl"
    committed = lock.is_file() and git("ls-files", "--error-unmatch", lock).returncode == 0
    command = ["init", "-backend=false", "-input=false", "-no-color"]
    if committed:
        command.append("-lockfile=readonly")
    else:
        # Shared modules and examples have no lock file to keep, so the cache may fill it.
        env["TF_PLUGIN_CACHE_MAY_BREAK_DEPENDENCY_LOCK_FILE"] = "true"
    before = lock.read_bytes() if lock.is_file() else None
    try:
        result = run(terraform(), *command, cwd=folder, capture=True, **env)
        yield env if result.returncode == 0 else None
    finally:
        if before is None:
            lock.unlink(missing_ok=True)
        elif not committed:
            lock.write_bytes(before)


def check_fmt():
    """Formatting of every Terraform file."""
    return run(terraform(), "fmt", "-check", "-recursive", "-diff").returncode == 0


def check_validate():
    """Syntax, types, and references in every folder. Needs network access to the registry."""
    good = True if folders() else None
    for folder in folders():
        if re.search(r"\bconfiguration_aliases\s*=", code(folder)):
            # Terraform cannot validate such a module without a caller that passes the providers.
            if not any(folder.glob("examples/*/*.tf")):
                print(f"{folder.relative_to(ROOT).as_posix()} takes provider aliases, so it needs an example to validate it")
                good = False
            continue
        with initialized(folder) as env:
            passed = env is not None and run(terraform(), "validate", "-no-color", cwd=folder, **env).returncode == 0
        good = good and passed
    return good


def check_lock():
    """Every folder with a backend has a committed lock file."""
    good = None
    for folder in folders():
        if re.search(r'^\s*(backend\s+"|cloud\s*\{)', code(folder), re.M):
            good = good is not False
            lock = folder / ".terraform.lock.hcl"
            if git("ls-files", "--error-unmatch", lock).returncode:
                print(f"{lock.relative_to(ROOT).as_posix()} is missing or not committed")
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
    tested = [tests.parent for tests in folders("unit*.tftest.hcl") if tests.name == "tests"]
    untested = [module for module in shared_modules() if module not in tested]
    for module in untested:
        print(f"{module.relative_to(ROOT).as_posix()} is a shared module without tests/unit.tftest.hcl")
    good = not untested if tested or untested else None
    for module in tested:
        # A filter needs the system's own path separator, or it matches nothing and passes.
        filters = [f"-filter={p.relative_to(module)}" for p in sorted(module.glob("tests/unit*.tftest.hcl"))]
        with initialized(module) as env:
            if env is None:
                good = False
                continue
            result = run(terraform(), "test", "-no-color", *filters, cwd=module, capture=True, **env)
        if result.returncode or not re.search(r"Success! [1-9]\d* passed, 0 failed", result.stdout):
            good = False
    return good


# In the order to run them: the cheapest first.
CHECKS = {name[len("check_"):]: value for name, value in list(globals().items()) if name.startswith("check_")}


def main(argv=None):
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
    results = {}
    for name in [n for n in CHECKS if n in args.checks or not args.checks]:
        print(f"\n== {name} ==", flush=True)
        try:
            results[name] = {True: PASSED, False: FAILED, None: NOTHING}[CHECKS[name]()]
        except CannotRun as error:
            print(error)
            results[name] = f"{NOT_RUN}: {error}"
    print("\n== summary ==")
    for name, result in results.items():
        print(f"{name:10}{result}")
    if FAILED in results.values():
        return 1
    return 2 if any(r.startswith(NOT_RUN) for r in results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
