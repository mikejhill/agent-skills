#!/usr/bin/env python3
"""Copy the skill's project files for one target into a folder, trimmed to that target.

Only creates files. One that already exists with other content, or that a link
would place outside the folder, is left alone and listed under "kept". When that
includes package.json, "package_json" holds the generated one to merge by hand.
Prints JSON: {"written": [...], "kept": [...], "package_json": {...} | null}.
Works on Windows, macOS, and Linux. Stdlib only, Python 3.10+.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FOLDERS = {
    "cli": "cli", "library": "cli", "cli-library": "cli", "scripts": "cli", "service": "service", "browser": "browser",
}
# Paths (files or folders) a target does not need
OMIT = {
    "cli": ("src/index.ts",),
    "library": ("src/main.ts", "src/cli", "tests/cli", "tests/e2e"),
    "scripts": (
        "src", "tests", "scripts", ".dependency-cruiser.mjs", "stryker.config.json", "tsconfig.build.json", "vitest.config.ts",
    ),
    "browser": ("tsconfig.build.json",),
}
SAMPLES = ("src", "scripts", "tests", "index.html")
SETUP = "tests/setup.ts"  # vitest.config.ts loads it, so every project keeps it
# Exact replacements in copied files; a missing match is an error, so an edited asset cannot break one silently
EDITS = {
    "cli": {
        "knip.json": [('"src/index.ts", ', "")],
        "src/stats/index.ts": [('export type { TextStats } from "./core/models.ts";\n', "")],
    },
    "library": {
        "src/index.ts": [(", UsageError", "")],
        "src/shared/errors.ts": [
            ("\n/** Command-line arguments are missing or invalid. */\nexport class UsageError extends AppError {}\n", ""),
        ],
    },
    "scripts": {
        "knip.json": [('"src/index.ts", ', ""), ('["src/**/*.ts", "tests/**/*.ts", "scripts/**/*.ts"]', '["scripts/**/*.ts"]')],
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
# package.json fields, scripts, and devDependencies a target does not need
LIBRARY_FIELDS = ("types", "exports")
DROP = {
    "cli": (*LIBRARY_FIELDS, "@arethetypeswrong/cli"),
    "library": ("bin", "dev", "test:e2e"),
    "scripts": (
        *LIBRARY_FIELDS, "bin", "files",
        "dev", "clean", "build", "verify", "boundaries", "test", "test:e2e", "test:performance", "test:mutation", "package:check",
        "@arethetypeswrong/cli", "@stryker-mutator/core", "@stryker-mutator/vitest-runner", "@vitest/coverage-v8",
        "dependency-cruiser", "fast-check", "publint",
    ),
}
# With --config-only: scripts whose files are not copied, and tools only those files use
DROP_WITH_SAMPLES = (
    "test:e2e", "test:performance", "test:load", "fast-check", "autocannon", "@types/autocannon", "@axe-core/playwright",
)
REQUIRED = ("package.json", "tsconfig.json", "eslint.config.mjs", ".gitignore")
SAMPLE_COMMAND = "word-stats"  # the CLI sample's name, also in its usage text and tests
NAME = re.compile(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*")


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
        if config_only and within(path, SAMPLES):
            continue
        for old, new in edits:
            if files.get(path, "").count(old) != 1:
                raise ValueError(f"skill asset {path} does not contain {old!r} exactly once; update EDITS")
            files[path] = files[path].replace(old, new)
    return files


def trim_package(package: dict, target: str, config_only: bool) -> dict:
    """Drop what the target does not need, and every step that runs a dropped script."""
    drop = {*DROP.get(target, ()), *(DROP_WITH_SAMPLES if config_only else ())}
    package = {key: value for key, value in package.items() if key not in drop}
    package["devDependencies"] = {key: value for key, value in package["devDependencies"].items() if key not in drop}
    dropped_steps = {f"pnpm run {name}" for name in drop}
    if "exports" in drop:
        dropped_steps.add("attw reports/package.tgz --profile esm-only")
    package["scripts"] = {
        name: " && ".join(step for step in command.split(" && ") if step not in dropped_steps)
        for name, command in package["scripts"].items()
        if name not in drop
    }
    if target == "scripts":
        package["private"] = True
    return package


def blocked(folder: Path, destination: Path) -> bool:
    """Whether something other than a plain new file is at destination, or a link leads it out of folder."""
    return destination.is_symlink() or destination.exists() or not destination.resolve().is_relative_to(folder.resolve())


def create(target: str, folder: Path, name: str | None, config_only: bool) -> dict:
    """Write the target's files that do not exist yet and report the rest."""
    if name and not NAME.fullmatch(name):
        raise ValueError(f"invalid package name {name!r}; use lowercase letters, digits, and hyphens, such as csv-to-json")
    files = collect(target, config_only)
    for path in REQUIRED:
        if path not in files:
            raise ValueError(f"skill asset {path} is missing; reinstall the skill")
    package = trim_package(json.loads(files["package.json"]), target, config_only)
    if name:
        package["name"] = name
    files["package.json"] = json.dumps(package, indent=2, ensure_ascii=False) + "\n"
    if name and FOLDERS[target] == "cli":
        command = name.split("/")[-1]
        files = {
            path: text if path == "package.json" else text.replace(SAMPLE_COMMAND, command) for path, text in files.items()
        }
        if "bin" in package:
            package["bin"] = {command: package["bin"][SAMPLE_COMMAND]}
            files["package.json"] = json.dumps(package, indent=2, ensure_ascii=False) + "\n"

    written, kept = [], []
    for path, text in files.items():
        destination = folder / path
        if blocked(folder, destination):
            same = destination.is_file() and destination.read_bytes().replace(b"\r\n", b"\n") == text.encode()
            if not same:
                kept.append(path)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        written.append(path)
    return {"written": written, "kept": kept, "package_json": package if "package.json" in kept else None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Copy the TypeScript project files for one target, trimmed to it. Only creates files.",
        epilog="example: python3 new_project.py cli ./csv-to-json --name csv-to-json",
    )
    parser.add_argument("target", choices=sorted(FOLDERS))
    parser.add_argument("folder", type=Path, help="project root; created if missing")
    parser.add_argument("--name", help="package name, and the command name of a CLI")
    parser.add_argument("--config-only", action="store_true", help="configuration and scripts, without the sample code")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(create(args.target, args.folder, args.name, args.config_only), indent=1))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
