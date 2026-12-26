#!/usr/bin/env python3
"""Copy the skill's Gradle project files for one target into a folder, under the project's own names.

Only creates files. One that already exists with other content, or that a link
would place outside the folder, is left alone and listed under "kept".
Prints JSON: {"written": [...], "kept": [...]}.
Works on Windows, macOS, and Linux. Stdlib only, Python 3.10+.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "project"
PROJECT = "word-stats"  # the sample's names, also in file paths
PACKAGE = "com.example.wordstats"
TARGETS = ("cli", "library")
MAIN, TEST, FIXTURES = (f"src/{kind}/java/{PACKAGE.replace('.', '/')}" for kind in ("main", "test", "testFixtures"))
# Paths (files or folders) a library does not need
LIBRARY_OMITS = (f"{MAIN}/Main.java", f"{MAIN}/package-info.java", f"{MAIN}/cli", f"{TEST}/cli")
# Exact replacements for a library; a missing match is an error, so an edited asset cannot break one silently
LIBRARY_EDITS = {
    "gradle/libs.versions.toml": [('picocli = { module = "info.picocli:picocli", version = "4.7.7" }\n', "")],
    "build.gradle.kts": [
        ("    application\n", ""),
        ("    `java-test-fixtures`\n", "    `java-library`\n    `java-test-fixtures`\n"),
        (f'application {{\n    mainClass = "{PACKAGE}.Main"\n}}\n\n', ""),
        ("    implementation(libs.picocli)\n    implementation(libs.jspecify)\n", "    api(libs.jspecify)\n"),
        (
            "// Coverage: the composition root is the only exclusion.\n"
            f'val coverageExclusions = listOf("{PACKAGE.replace(".", "/")}/Main.class")\n\n',
            "",
        ),
        ("    classDirectories.setFrom(files(classDirectories.files.map { fileTree(it) { exclude(coverageExclusions) } }))\n", ""),
        ("    classDirectories.setFrom(tasks.jacocoTestReport.map { it.classDirectories })\n", ""),
        (f'    excludedClasses = setOf("{PACKAGE}.Main")\n', ""),
    ],
}
# What --config-only keeps from src/: files that configure the tests
TEST_CONFIG = ("src/test/resources/junit-platform.properties", f"{TEST}/ArchitectureTest.java", f"{TEST}/package-info.java")
FILES = (
    "build.gradle.kts", "settings.gradle.kts", "gradle.properties", "gradle/libs.versions.toml",
    "config/checkstyle/checkstyle.xml", "src/test/resources/junit-platform.properties",
    ".gitignore", ".gitattributes", ".editorconfig",
    *(f"{folder}/package-info.java" for folder in (MAIN, f"{MAIN}/cli", f"{MAIN}/shared", f"{MAIN}/stats")),
    *(f"{folder}/stats/{layer}/package-info.java" for folder in (MAIN, TEST) for layer in ("adapters", "core")),
    f"{TEST}/package-info.java", f"{TEST}/cli/package-info.java", f"{FIXTURES}/stats/package-info.java",
    f"{MAIN}/Main.java", f"{MAIN}/cli/Application.java", f"{MAIN}/cli/ExitCode.java", f"{MAIN}/shared/AppException.java",
    *(f"{MAIN}/stats/{name}.java" for name in (
        "StatsFeature", "StatsService", "TextSource", "TextStats", "TextUnavailableException",
        "adapters/FileTextSource", "core/SummarizeText", "core/WordCounter",
    )),
    f"{TEST}/ArchitectureTest.java", f"{TEST}/cli/ApplicationTest.java", f"{TEST}/stats/adapters/FileTextSourceTest.java",
    f"{TEST}/stats/core/SummarizeTextTest.java", f"{TEST}/stats/core/WordCounterTest.java",
    f"{FIXTURES}/stats/InMemoryTextSource.java",
)
DEVICES = re.compile(r"con|aux|nul|prn|(?:com|lpt)[1-9]")  # file names that Windows reserves
PLATFORM = ("java", "javax", "jdk", "netscape.javascript", "sun", "com.sun", "org.ietf.jgss", "org.w3c.dom", "org.xml.sax")  # packages of the JDK
GROOVY_BUILD = ("build.gradle", "settings.gradle")  # Gradle reads these instead of their .kts counterparts
NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
PACKAGE_NAME = re.compile(r"[a-z]+(?:\.[a-z][a-z0-9]*)+")
KEYWORDS = frozenset(
    "abstract assert boolean break byte case catch char class const continue default do double else enum extends false "
    "final finally float for goto if implements import instanceof int interface long native new null package private "
    "protected public return short static strictfp super switch synchronized this throw throws transient true try void "
    "volatile while".split()
)


def within(path: str, roots: tuple[str, ...]) -> bool:
    return any(path == root or path.startswith(root + "/") for root in roots)


def collect(target: str, config_only: bool) -> dict[str, str]:
    """Return the target's files as {path: text}, still under the sample's names."""
    for path in FILES:
        if not (ASSETS / path).is_file():
            raise ValueError(f"skill asset {path} is missing; reinstall the skill with its dotfiles")
    files = {path: (ASSETS / path).read_text(encoding="utf-8") for path in FILES}
    if target == "library":
        files = {path: text for path, text in files.items() if not within(path, LIBRARY_OMITS)}
        for path, edits in LIBRARY_EDITS.items():
            for old, new in edits:
                if files[path].count(old) != 1:
                    raise ValueError(f"skill asset {path} does not contain {old!r} exactly once; update LIBRARY_EDITS")
                files[path] = files[path].replace(old, new)
    if config_only:
        files = {path: text for path, text in files.items() if path in TEST_CONFIG or not path.startswith("src/")}
    return files


def rename(text: str, name: str, package: str) -> str:
    """Replace the sample's project, package, path, and group names."""
    text = text.replace(PACKAGE, package).replace(PACKAGE.replace(".", "/"), package.replace(".", "/"))
    text = text.replace('group = "com.example"', f'group = "{package.rpartition(".")[0]}"')
    return text.replace(PROJECT, name)


def outside(folder: Path, destination: Path) -> bool:
    """Whether a link leads destination out of folder."""
    return not destination.resolve().is_relative_to(folder.resolve())


def check_names(name: str, package: str) -> None:
    if not NAME.fullmatch(name) or DEVICES.fullmatch(name):
        raise ValueError(f"invalid project name {name!r}; use lowercase words joined by hyphens, such as log-digest")
    segments = package.split(".")
    reserved = KEYWORDS & set(segments) or any(DEVICES.fullmatch(segment) for segment in segments)
    if not PACKAGE_NAME.fullmatch(package) or reserved or any(f"{package}.".startswith(f"{root}.") for root in PLATFORM):
        raise ValueError(f"invalid package {package!r}; use a lowercase reverse domain and app, such as com.acme.logdigest")


def check_folder(folder: Path, paths: Iterable[str]) -> None:
    """Reject a folder where the files could not all be written or would have no effect."""
    for path in GROOVY_BUILD:
        if (folder / path).exists():
            raise ValueError(f"{path} exists, and Gradle would read it instead of {path}.kts; convert or remove it first")
    for path in paths:
        if outside(folder, folder / path):
            continue
        if (folder / path).is_dir():
            raise ValueError(f"{folder / path} is a folder, but the project needs a file there")
        for parent in (folder / path).relative_to(folder).parents:
            place = folder / parent
            if (place.exists() or place.is_symlink()) and not place.is_dir():
                raise ValueError(f"{place} is not a folder, but the project needs one there")


def create(target: str, folder: Path, name: str, package: str, config_only: bool) -> dict[str, list[str]]:
    """Write the target's files that do not exist yet and report the rest."""
    check_names(name, package)
    files = {rename(path, name, package): rename(text, name, package) for path, text in collect(target, config_only).items()}
    check_folder(folder, files)
    written, kept = [], []
    for path, text in files.items():
        destination = folder / path
        if outside(folder, destination):  # never read through the link
            kept.append(path)
            continue
        if destination.exists() or destination.is_symlink():
            if not destination.exists() or destination.read_bytes().replace(b"\r\n", b"\n") != text.encode():
                kept.append(path)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        written.append(path)
    return {"written": written, "kept": kept}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Copy the Gradle project files for one target, trimmed to it. Only creates files.",
        epilog="example: python3 new_project.py cli ./log-digest --name log-digest --package com.acme.logdigest",
    )
    parser.add_argument("target", choices=TARGETS)
    parser.add_argument("folder", type=Path, help="project root; created if missing")
    parser.add_argument("--name", required=True, help="project name, and the command name of a CLI")
    parser.add_argument("--package", required=True, help="application package: reverse domain plus app")
    parser.add_argument("--config-only", action="store_true", help="build and test configuration, without the sample code")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(create(args.target, args.folder, args.name, args.package, args.config_only), indent=1))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
