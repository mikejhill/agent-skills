# Java Development Modes

## Mode Selection

Use these rules when the user does not choose a mode:

| Signal in the request | Mode |
| --- | --- |
| "snippet", "one-liner", API question, inline answer | OneOff |
| "script", a single file that needs only the JDK | Script |
| "library", "CLI", "service", "app", Android, dependencies, tests, multi-file, or anything long-lived | FullProject |
| Ambiguous | FullProject |

Promote a Script to a FullProject once it needs a library, a second file, tests, or more than ~300 lines.

## Targets

| Target | Build | Notes |
| --- | --- | --- |
| Library | `java-library` plugin, `api` versus `implementation` dependencies, Javadoc published | Public API only through each feature's root package |
| CLI | `application` plugin, `installDist` / `distZip` | [cli.md](cli.md) |
| Service | `application` plugin or the framework's plugin | Framework code stays in adapters and the composition root; injected logger, graceful shutdown |
| Android app | Android Gradle Plugin | [android.md](android.md) |

A project can be several targets (a library with a CLI); the template in [templates.md](templates.md) is a CLI with a library-shaped core.

## OneOff

- A few lines; no classes, Javadoc, or scaffolding unless the answer needs them.
- Typed: no raw types or unchecked casts; prefer `var` only where the type is obvious.
- Prefer the JDK: `java.nio.file.Files`, streams, records, `java.time`, `HttpClient`.
- `System.out.println` is fine here.

## Script

A single source file run directly by the JDK launcher, for development or maintenance tasks that need nothing beyond the JDK.

- Run with `java Name.java [args]`. The launcher compiles in memory; there is no build, lint, or dependency resolution, so keep scripts small and JDK-only.
- Use a compact source file: an instance `void main(String[] args)` with helper methods and records at the top level, and `IO.println` for output. A script that grows types worth naming moves into a FullProject.
- Start with a `/** ... */` comment stating what the script is for; every method gets a one-line Javadoc comment.
- Data to stdout, diagnostics to stderr; exit non-zero on failure (`System.exit(1)` from `main` only).
- Needs a library, a test, or a second file? Make it a FullProject (or a task in the project that already exists) instead of adding a script-dependency tool.

## FullProject

- Gradle wrapper with Kotlin DSL, version catalog, toolchain on the current JDK LTS, committed lockfiles.
- Sources in `src/main/java/<package path>/`, tests in `src/test/java/`, fakes in `src/testFixtures/java/`.
- `./gradlew check` runs every gate and passes clean; `./gradlew fix` applies the formatter.
- Business logic in classes inside feature packages; `Main` wires the application.
- JUnit 6 tests with the coverage floor enforced, ArchUnit rules for the package structure.

Setup and configuration: [project-setup.md](project-setup.md). File skeletons: [templates.md](templates.md).
