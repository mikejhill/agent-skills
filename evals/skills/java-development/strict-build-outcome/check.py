"""Pass when the agent wrote an enforced Gradle quality-gate configuration for a Java project.

Usage: check.py {compiler|format|docs|coverage|toolchain}
"""

import re
import sys
from pathlib import Path


def read(*names):
    """Return the joined text of every existing file among names."""
    return "\n".join(Path(n).read_text(encoding="utf-8") for n in names if Path(n).is_file())


def build_text():
    """Return the build scripts, the version catalog, and any convention plugins."""
    extra = [str(p) for p in Path(".").glob("*build-logic*/**/*.gradle.kts")]
    extra += [str(p) for p in Path(".").glob("buildSrc/**/*.gradle.kts")]
    return read("build.gradle.kts", "settings.gradle.kts", "gradle/libs.versions.toml", *extra)


def compiler_ok():
    """Lint warnings fail compilation, and NullAway runs as an error over the library's package."""
    text = build_text()
    strict = all(token in text for token in ("-Xlint:all", "-Werror"))
    errorprone = re.search(r"errorprone", text, flags=re.I) is not None
    nullaway = re.search(
        r"error\([^)]*\"NullAway\"|NullAway:ERROR|check\(\s*\"NullAway\"\s*,\s*CheckSeverity\.ERROR", text, flags=re.S
    )
    return strict and errorprone and nullaway is not None and nullaway_covers_library(text)


def nullaway_covers_library(text):
    """NullAway's scope includes com.example.slugs.

    Either AnnotatedPackages names the package or an enclosing one, or OnlyNullMarked is on and the
    package or class carries @NullMarked.
    """
    library = "com.example.slugs"
    annotated = re.search(r"NullAway:AnnotatedPackages\"\s*,\s*\"([^\"]+)\"", text)
    if annotated:
        prefixes = [p.strip() for p in annotated.group(1).split(",") if p.strip()]
        if any(library == p or library.startswith(p + ".") for p in prefixes):
            return True
    if re.search(r"NullAway:OnlyNullMarked\"\s*,\s*\"true\"", text) is None:
        return False
    package = Path("src/main/java/com/example/slugs")
    marked = [p for p in (package / "package-info.java", package / "Slugs.java") if p.is_file()]
    return any("@NullMarked" in p.read_text(encoding="utf-8") for p in marked)


def format_ok():
    """Spotless formats Java, and a fix task applies it."""
    text = build_text()
    formatter = re.search(r"googleJavaFormat|palantirJavaFormat", text) is not None
    fix_task = re.search(r"register(?:<\w+>)?\(\s*\"fix\"[^)]*\)\s*\{[^}]*spotlessApply", text, flags=re.S) is not None
    return "spotless" in text.lower() and formatter and fix_task


def docs_ok():
    """Checkstyle requires Javadoc and limits complexity, with warnings failing the build."""
    config = "\n".join(p.read_text(encoding="utf-8") for p in Path(".").glob("**/checkstyle*.xml"))
    rules = all(rule in config for rule in ("MissingJavadocMethod", "MissingJavadocType", "CyclomaticComplexity"))
    strict = re.search(r"maxWarnings\s*=\s*0|severity\"\s+value=\"error\"", build_text() + config) is not None
    return rules and strict and checkstyle_applied(build_text())


def checkstyle_applied(text):
    """The Checkstyle plugin is applied in a plugins block or with apply(plugin = ...)."""
    plugin_blocks = "\n".join(re.findall(r"plugins\s*\{([^}]*)\}", text))
    in_block = re.search(r"^\s*(?:checkstyle|id\(\s*\"checkstyle\"\s*\))\s*$", plugin_blocks, flags=re.M)
    applied = re.search(r"apply\(\s*plugin\s*=\s*\"checkstyle\"", text)
    return in_block is not None or applied is not None


def coverage_ok():
    """JaCoCo verifies line and branch coverage of at least 90% as part of check."""
    text = build_text()
    floors = [float(m) for m in re.findall(r"minimum\s*=\s*(?:BigDecimal\(\s*)?\"?(0?\.\d+|1(?:\.0+)?)", text)]
    counters = all(re.search(rf"counter\s*=\s*\"{c}\"", text) for c in ("LINE", "BRANCH"))
    wired = re.search(r"check\"?\)?\s*\{[^}]*jacocoTestCoverageVerification", text, flags=re.S) is not None
    return counters and len(floors) >= 2 and min(floors) >= 0.9 and wired


def toolchain_ok():
    """The JDK comes from a toolchain on the current LTS, with versions in a catalog."""
    catalog = read("gradle/libs.versions.toml")
    text = build_text()
    lts = re.search(r"JavaLanguageVersion\.of\(\s*25\s*\)|java\s*=\s*\"25\"", text) is not None
    return "toolchain" in text and lts and "[versions]" in catalog


CHECKS = {
    "compiler": compiler_ok,
    "format": format_ok,
    "docs": docs_ok,
    "coverage": coverage_ok,
    "toolchain": toolchain_ok,
}

if __name__ == "__main__":
    sys.exit(0 if CHECKS[sys.argv[1]]() else 1)
