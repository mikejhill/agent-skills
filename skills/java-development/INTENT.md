# Intent

Hold Java and JVM projects to the same standard as the Python and TypeScript skills: one predefined toolset, a concrete feature-first layout, strict gates enforced by configuration, and one reproducible check task. Kotlin and Android map the same rules onto their tools.

## Goals

1. Parity with the Python and TypeScript standards: each concept has a JVM adaptation (table below), at the same level of decisiveness.
2. New work gets strict, reproducible defaults; existing repositories keep their working build tool and tooling.
3. Every configuration and template is verified in an isolated fixture before it ships.
4. Generic principles come from the user's language-agnostic standards (repository baseline, quality gates, architecture and package layout, documentation, test design) when they exist; this skill supplies the JVM tools and mappings and stays complete on its own.
5. Nothing personal leaks, and nothing is published, accepted, or pushed on the user's behalf.

| Concept | Python | TypeScript | Java |
| --- | --- | --- | --- |
| Runtime and dependencies | uv, lockfile | `.node-version`, pnpm, lockfile | JDK LTS toolchain, Gradle wrapper, version catalog, dependency locking |
| Formatter | ruff format | Prettier | google-java-format through Spotless |
| Linter | ruff | typed ESLint | `-Xlint:all -Werror`, Error Prone with extra checks |
| Type checker | strict ty | strict tsc | javac plus NullAway in JSpecify mode |
| Documentation presence | ruff pydocstyle | eslint-plugin-jsdoc | Checkstyle Javadoc checks, doclint, `javadoc -Xwerror` |
| Boundaries | import-linter | dependency-cruiser | ArchUnit rules generic over features |
| Task runner | `poe check` / `poe fix` | `pnpm check` / `pnpm fix` | `./gradlew check` / `./gradlew fix` |
| Tests and coverage | pytest, 90% | Vitest, 90% | JUnit 6, AssertJ, jqwik, JaCoCo line and branch 90% |
| Random order | pytest-randomly | Vitest shuffle | JUnit random orderers, seed printed by Gradle |
| Mutation (advisory) | mutmut | StrykerJS | PIT |
| Script mode | PEP 723 script | `scripts/<name>.ts` | `java Name.java` compact source file |
| Composition root | `__main__` | `main.ts` | `Main` |

## Requirements

- Predefined toolset: JDK LTS, Gradle 9 wrapper with Kotlin DSL, version catalog, dependency locking, foojay toolchain resolver, Spotless with google-java-format, Error Prone, NullAway, JSpecify, Checkstyle, JUnit 6, AssertJ, jqwik, ArchUnit, JaCoCo, PIT, picocli for CLIs.
- Divide by feature, never by technical role: package per feature, `core` and `adapters` inside a growing feature, Gradle module per feature at the units stage; enforced by ArchUnit and module dependencies.
- Strict rules enforced by configuration: warnings as errors, nullness, documentation presence including private members, complexity 10, nesting 3, no console output outside the composition root.
- Coverage floor fails `check`; mutation never gates a merge.
- Kotlin and Android keep the same slots with their tools; device and destructive tests never touch a personal device.
- Do not name other skills; refer to repository-baseline, quality-gate, architecture, documentation, and test-design standards by capability.

## Validation record

2026-12-18 fixture (Linux, OpenJDK 25.0.5, Gradle 9.9.4): the `word-stats` CLI, now in `assets/project/`, passed `./gradlew check` (22 tests, 97% line and 100% branch coverage). Negative probes confirmed failures for `System.out` in a feature, a NullAway violation, a missing Javadoc, a formatting change, an unused variable, the coverage floor, nesting depth, a feature cycle, `shared` importing a feature, `Main` and a second feature reaching into a feature's adapters, and I/O in `core`. `installDist` produced a launcher with exit codes 0, 1, and 2 and the manifest version; `./gradlew pitest` ran (85% mutation score); `java Name.java` ran a compact source file. Kotlin fixture (same JDK and Gradle): Kotlin 2.5.0, detekt 2.0.0-alpha.8, ktlint 1.8.0, Kover 0.9.11 passed `check`; warnings as errors, explicit API, detekt documentation, nesting, and unused-variable rules, ktlint, and the Kover floor each failed on a deliberate violation. Not exercised: Windows and macOS, Android, Maven, multi-module convention plugins, Testcontainers.

2026-12-25 (same system): projects that `scripts/new_project.py` created passed `./gradlew check` after `./gradlew fix`: a CLI, a library, and `--config-only` for a library with its own class. The CLI's installed distribution exited 0, 1, and 2. Not exercised: writing the wrapper with a freshly installed Gradle, Windows, macOS.

## Log

- 2026-11-10: Imported into the SkillSinc library layout from a production Android app's conventions.
- 2026-11-22: [agent] Migrated to the skill-development standard; detail moved to references.
- 2026-12-18: [agent] Rebuilt to Python and TypeScript parity: modes, predefined and verified toolset, feature-first package structure (replacing layer-first `-core-*`/`-data-*`/`-feature-*` modules), shared gate policy deferred to central standards, mutation made advisory, Android and Kotlin moved to profiles.
- 2026-12-25: Move the templates into `assets/`, because the user's skill-writing standards require it.
- 2026-12-25: [agent] `templates.md` and the configuration blocks of `project-setup.md` became one buildable project in `assets/project/`. `scripts/new_project.py` copies it under the project's own name and package for a CLI or a library, so an agent neither reads nor retypes the files; the TypeScript standard gained from the same design. The library variant is new: its changes were only implied before. Every package now has its `package-info.java`, which the templates showed for one package only.
- 2026-12-25: [agent] The script refuses a folder with a Groovy build, because Gradle reads `build.gradle` before `build.gradle.kts` and the new gates would silently never run.
