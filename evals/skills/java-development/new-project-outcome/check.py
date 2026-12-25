"""Pass when the agent created a complete, strict Gradle project named log-digest.

Usage: check.py {compiler|packages|architecture|sample|names|dotfiles}
"""

import re
import sys
from pathlib import Path

ROOT = Path("src/main/java/com/acme/logdigest")


def read(*names):
    """Return the joined text of every existing file among names."""
    return "\n".join(Path(n).read_text(encoding="utf-8") for n in names if Path(n).is_file())


def code(*names):
    """Return the joined text without comments."""
    return re.sub(r"(?s)/\*.*?\*/|(?m:(?:^|(?<=\s))//.*?$)", "", read(*names))


def sources():
    return [p for p in Path("src").rglob("*.java") if p.is_file()]


def compiler_ok():
    """Lint warnings fail compilation, and NullAway runs as an error in JSpecify mode over the application."""
    build = code("build.gradle.kts")
    nullaway = re.search(r"error\([^)]*\"NullAway\"|check\(\s*\"NullAway\"\s*,\s*CheckSeverity\.ERROR", build)
    marked = r"NullAway:OnlyNullMarked(?:\"\s*,\s*\"|=)true"
    scope = re.search(marked + r"|NullAway:AnnotatedPackages(?:\"\s*,\s*\"|=)com\.acme\b", build)
    jspecify = re.search(r"NullAway:JSpecifyMode(?:\"\s*,\s*\"|=)true", build)
    return "-Xlint:all" in build and "-Werror" in build and nullaway is not None and scope and jspecify


def packages_ok():
    """Every package of the application has a @NullMarked package-info.java."""
    folders = {p.parent for p in sources() if p.is_relative_to(ROOT)}
    marked = r"@(?:org\.jspecify\.annotations\.)?NullMarked\b"
    return bool(folders) and all(re.search(marked, code(folder / "package-info.java")) for folder in folders)


def scans_application(test):
    """Whether an ArchUnit test imports the application's package, named directly or through a constant."""
    scan = re.search(r"@AnalyzeClasses\(.*?\bpackages\s*=\s*\{?\s*([^,)}]+)|\bimportPackages\(\s*([^,)]+)", test, flags=re.S)
    if "com.tngtech.archunit" not in test or not re.search(r"@(?:ArchTest|Test)\b", test) or scan is None:
        return False
    target = (scan[1] or scan[2]).strip()
    if not target.startswith('"'):
        constant = re.search(rf"\bString\s+{re.escape(target.rpartition('.')[2])}\s*=\s*(\"[^\"]*\")", test)
        target = constant[1] if constant else ""
    return re.fullmatch(r'"com\.acme\.logdigest(?:\.\.)?"', target) is not None


def architecture_ok():
    """An ArchUnit test scans the package, and no top-level package is named for a technical role."""
    scans = any(scans_application(code(p)) for p in Path("src/test").rglob("*.java"))
    roles = {"controller", "service", "repository", "model", "dto", "util", "utils", "common"}
    return scans and ROOT.is_dir() and not roles & {p.name for p in ROOT.iterdir() if p.is_dir()}


def main_class():
    """The file of the build's main class, or None."""
    main = re.search(r"mainClass\s*(?:=|\.set\()\s*\"com\.acme\.logdigest\.([\w.]+)\"", code("build.gradle.kts"))
    file = ROOT / (main[1].replace(".", "/") + ".java") if main else None
    return file if file and file.is_file() else None


def sample_ok():
    """The main class can start, every application class it imports exists, and JUnit runs behavior tests."""
    main = main_class()
    if main is None:
        return False
    package = ".".join(main.parent.relative_to("src/main/java").parts)
    starts = re.search(rf"(?m)^package\s+{re.escape(package)};", code(main)) and re.search(r"\bvoid\s+main\s*\(", code(main))
    imports = {i for p in sources() if p.is_relative_to(ROOT) for i in re.findall(r"(?m)^import\s+(com\.acme\.[\w.]+);", code(p))}
    files = [Path("src/main/java", *name.split(".")) for name in imports]  # a nested class is in its outer class's file
    resolved = all(f.with_suffix(".java").is_file() or f.parent.with_suffix(".java").is_file() for f in files)
    junit = re.search(r"\buseJUnit(?:Platform|Jupiter)\(", code("build.gradle.kts"))
    tests = [code(p) for p in Path("src/test").rglob("*.java")]
    behavior = any(re.search(r"@(?:Test|ParameterizedTest|Property)\b", t) and "com.tngtech.archunit" not in t for t in tests)
    return starts and resolved and junit and behavior


def names_ok():
    """The project, main class, and command carry the new names, and no sample name is left."""
    build = read("build.gradle.kts", "settings.gradle.kts")
    everything = build + "".join(read(p) for p in sources())
    return main_class() and re.search(r"rootProject\.name\s*=\s*\"log-digest\"", build) and not re.search("word-?stats", everything)


def dotfiles_ok():
    """Build output is ignored, and line endings and editor settings are fixed."""
    ignored = read(".gitignore")
    return ".gradle" in ignored and "build/" in ignored and "eol=lf" in read(".gitattributes") and "root" in read(".editorconfig")


CHECKS = {
    "compiler": compiler_ok, "packages": packages_ok, "architecture": architecture_ok, "sample": sample_ok,
    "names": names_ok, "dotfiles": dotfiles_ok,
}

if __name__ == "__main__":
    sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
