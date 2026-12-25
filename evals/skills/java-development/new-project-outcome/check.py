"""Pass when the agent created a complete, strict Gradle project named log-digest.

Usage: check.py {compiler|packages|architecture|names|dotfiles}
"""

import re
import sys
from pathlib import Path

ROOT = Path("src/main/java/com/acme/logdigest")


def read(*names):
    """Return the joined text of every existing file among names."""
    return "\n".join(Path(n).read_text(encoding="utf-8") for n in names if Path(n).is_file())


def sources():
    return [p for p in Path("src").rglob("*.java") if p.is_file()]


def compiler_ok():
    """Lint warnings fail compilation, and NullAway runs as an error over marked code."""
    build = re.sub(r"(?m)(^|\s)//.*$", "", read("build.gradle.kts"))
    nullaway = re.search(r"error\([^)]*\"NullAway\"|check\(\s*\"NullAway\"\s*,\s*CheckSeverity\.ERROR", build)
    return "-Xlint:all" in build and "-Werror" in build and nullaway is not None and "NullAway:" in build


def packages_ok():
    """Every package of the application has a @NullMarked package-info.java."""
    folders = {p.parent for p in sources() if p.is_relative_to(ROOT)}
    return bool(folders) and all("@NullMarked" in read(folder / "package-info.java") for folder in folders)


def architecture_ok():
    """An ArchUnit test scans the package, and no top-level package is named for a technical role."""
    tests = [read(p) for p in Path("src/test").rglob("*.java")]
    scans = any("com.tngtech.archunit" in t and "@ArchTest" in t and "com.acme.logdigest" in t for t in tests)
    roles = {"controller", "service", "repository", "model", "dto", "util", "utils", "common"}
    return scans and ROOT.is_dir() and not roles & {p.name for p in ROOT.iterdir() if p.is_dir()}


def names_ok():
    """The project, main class, and command carry the new names, and no sample name is left."""
    build = read("build.gradle.kts", "settings.gradle.kts")
    main = re.search(r"mainClass\s*(?:=|\.set\()\s*\"com\.acme\.logdigest\.([\w.]+)\"", build)
    exists = main is not None and (ROOT / (main[1].replace(".", "/") + ".java")).is_file()
    everything = build + "".join(read(p) for p in sources())
    return exists and re.search(r"rootProject\.name\s*=\s*\"log-digest\"", build) and not re.search("word-?stats", everything)


def dotfiles_ok():
    """Build output is ignored, and line endings and editor settings are fixed."""
    ignored = read(".gitignore")
    return ".gradle" in ignored and "build/" in ignored and "eol=lf" in read(".gitattributes") and "root" in read(".editorconfig")


CHECKS = {
    "compiler": compiler_ok, "packages": packages_ok, "architecture": architecture_ok, "names": names_ok, "dotfiles": dotfiles_ok,
}

if __name__ == "__main__":
    sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
