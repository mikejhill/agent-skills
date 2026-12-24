#!/usr/bin/env python3
"""Copy the skill's project files for one target into a folder, trimmed to that target.

Never overwrites: a file that already exists with other content is left alone and
listed under "kept", and package.json is merged with existing values winning.
Prints JSON: {"written": [...], "kept": [...], "package_json": {...}}.
Works on Windows, macOS, and Linux. Stdlib only, Python 3.10+.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FOLDERS = {"cli": "cli", "library": "cli", "cli-library": "cli", "service": "service", "browser": "browser"}
# Paths (files or folders) a target does not need
OMIT = {
    "cli": ("src/index.ts",),
    "library": ("src/main.ts", "src/cli", "tests/cli", "tests/e2e"),
    "browser": ("tsconfig.build.json",),
}
SAMPLES = ("src", "scripts", "tests", "index.html")
SETUP = "tests/setup.ts"  # vitest.config.ts loads it, so every project keeps it
# Exact replacements in copied files; a missing match is an error, so an edited asset cannot break one silently
EDITS = {
    "cli": {
        "src/stats/index.ts": [('export type { TextStats } from "./core/models.ts";\n', "")],
    },
    "library": {
        "src/index.ts": [(", UsageError", "")],
        "src/shared/errors.ts": [
            ("\n/** Command-line arguments are missing or invalid. */\nexport class UsageError extends AppError {}\n", ""),
        ],
    },
    "browser": {
        ".dependency-cruiser.mjs": [('fileName: "tsconfig.json"', 'fileName: "tsconfig.app.json"')],
        "eslint.config.mjs": [
            ("import unicorn from", 'import playwright from "eslint-plugin-playwright";\nimport unicorn from'),
            (
                "  {\n    files: [\"**/tests/**",
                '  {\n    files: ["**/tests/e2e/**/*.spec.ts"],\n'
                '    extends: [playwright.configs["flat/recommended"]],\n  },\n'
                "  {\n    files: [\"**/tests/**",
            ),
        ],
    },
}
# What each script or manifest field needs to exist
SCRIPT_NEEDS = {
    "start": "src/main.ts",
    "test:e2e": "tests/e2e",
    "test:performance": "tests/performance",
    "test:load": "scripts/load-test.ts",
}
FIELD_NEEDS = {"bin": "src/main.ts", "types": "src/index.ts", "exports": "src/index.ts"}
IDENTITY = ("name", "version", "description", "bin")  # sample values an existing package never takes


def within(path: str, roots: tuple[str, ...]) -> bool:
    return any(path == root or path.startswith(root + "/") for root in roots)


def collect(target: str, config_only: bool) -> dict[str, str]:
    """Return the target's files as {destination path: text}, dotfile names restored."""
    files: dict[str, str] = {}
    for folder in ("common", FOLDERS[target]):
        for source in sorted((ASSETS / folder).rglob("*")):
            if source.is_file():
                relative = source.relative_to(ASSETS / folder)
                name = "." + relative.name[4:] if relative.name.startswith("dot-") else relative.name
                files[relative.with_name(name).as_posix()] = source.read_text(encoding="utf-8")
    files = {path: text for path, text in files.items() if not within(path, OMIT.get(target, ()))}
    if config_only:
        files = {path: text for path, text in files.items() if path == SETUP or not within(path, SAMPLES)}
    for path, edits in EDITS.get(target, {}).items():
        for old, new in edits if path in files else ():
            if files[path].count(old) != 1:
                raise SystemExit(f"error: {path} no longer contains {old!r} exactly once; update EDITS")
            files[path] = files[path].replace(old, new)
    return files


def trim_package(package: dict, exists) -> dict:
    """Drop scripts, fields, and tools whose files are not in the project."""
    scripts = package["scripts"]
    missing = [name for name, need in SCRIPT_NEEDS.items() if name in scripts and not exists(need)]
    entry = "index.html" if "vite" in scripts.get("dev", "") else "src/main.ts"
    if "dev" in scripts and not exists(entry):
        missing.append("dev")
    for name in missing:
        del scripts[name]
    scripts["verify"] = " && ".join(
        step for step in scripts["verify"].split(" && ") if step.removeprefix("pnpm run ") not in missing
    )
    for field, need in FIELD_NEEDS.items():
        if not exists(need):
            package.pop(field, None)
    if "exports" not in package and "package:check" in scripts:
        scripts["package:check"] = scripts["package:check"].split(" && attw")[0]
        package["devDependencies"].pop("@arethetypeswrong/cli", None)
    return package


def merge_package(current: dict, new: dict) -> tuple[dict, list[str]]:
    """Add what is missing from current; return the result and the differing keys it kept."""
    merged, kept = dict(current), []
    for key, value in new.items():
        if key in IDENTITY or (key == "devEngines" and "packageManager" in current):
            continue  # devEngines repeats the pnpm version, which must match packageManager
        if isinstance(value, dict) and isinstance(merged.get(key), dict) and key in ("scripts", "dependencies", "devDependencies"):
            kept += [f"{key}.{name}" for name in value if name in merged[key] and merged[key][name] != value[name]]
            merged[key] = {**value, **merged[key]}
        elif key not in merged:
            merged[key] = value
        elif merged[key] != value:
            kept.append(key)
    return merged, kept


def dump(value: dict) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def create(target: str, folder: Path, name: str | None, config_only: bool) -> dict:
    files = collect(target, config_only)

    def exists(path: str) -> bool:
        return (folder / path).exists() or any(within(file, (path,)) for file in files)

    package = trim_package(json.loads(files.pop("package.json")), exists)
    if config_only:
        package["devDependencies"].pop("fast-check", None)  # knip rejects it until a property test exists
    manifest = folder / "package.json"
    current: dict | None = None
    if manifest.exists():
        current = json.loads(manifest.read_text(encoding="utf-8-sig"))
        if not isinstance(current, dict):
            raise ValueError("package.json is not a JSON object")
    kept_keys: list[str] = []
    if current is None:
        if name and "bin" in package:
            package["bin"] = {name.split("/")[-1]: next(iter(package["bin"].values()))}
        package["name"] = name or package["name"]
    else:
        package, kept_keys = merge_package(current, package)
    if not exists("src/index.ts") and "knip.json" in files:
        files["knip.json"] = files["knip.json"].replace('"src/index.ts", ', "")

    written, kept = [], []
    for path, text in files.items():
        destination = folder / path
        if destination.exists():
            if not destination.is_file() or destination.read_bytes().replace(b"\r\n", b"\n") != text.encode():
                kept.append(path)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        written.append(path)
    if package != current:
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(dump(package), encoding="utf-8", newline="\n")
    state = "created" if current is None else "unchanged" if package == current else "merged"
    return {"written": written, "kept": kept, "package_json": {"state": state, "kept_values": kept_keys}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Copy the TypeScript project files for one target, trimmed to it. Never overwrites a file.",
        epilog="example: python3 new_project.py cli ./csv-to-json --name csv-to-json",
    )
    parser.add_argument("target", choices=sorted(FOLDERS))
    parser.add_argument("folder", type=Path, help="project root; created if missing")
    parser.add_argument("--name", help="package name for a new package.json")
    parser.add_argument("--config-only", action="store_true", help="configuration and scripts, without the sample code")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(create(args.target, args.folder, args.name, args.config_only), indent=1))
    except (OSError, ValueError) as error:
        print(f"error: {args.folder}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
