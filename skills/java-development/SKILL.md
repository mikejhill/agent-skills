---
name: java-development
description: >-
  Java and JVM standards for snippets, single-file programs, and Gradle
  projects: JDK LTS, Error Prone with NullAway, google-java-format,
  Checkstyle, JUnit 6, ArchUnit, JaCoCo, feature-first packages, Kotlin and
  Android. Use when writing, reviewing, or setting up Java, Kotlin, Gradle, or
  Android code.
---

# Java Development

Produce Java in one of three modes. This file holds the rules that always apply; load the references only when the task needs them. Kotlin and Android map the same rules onto their tools ([profiles.md](references/profiles.md), [android.md](references/android.md)).

## Modes

| Mode | Use when | Output |
| --- | --- | --- |
| **OneOff** | Snippet, expression, quick inline answer | A few typed lines, no file |
| **Script** | One self-contained file with no dependencies beyond the JDK | One `.java` file run with `java Name.java` |
| **FullProject** | Library, CLI, service, app, or anything with dependencies or tests | Gradle project with `src/main/java` and `src/test/java` |

Default to **FullProject** when ambiguous. Pick the target too: Library, CLI, Service, or Android app. Details: [references/modes.md](references/modes.md).

**Existing repositories:** inspect the build tool (Gradle or Maven), wrapper, toolchain, version catalog, and lint and test configuration first. Keep a working build tool, formatter, linter, and test framework; a narrow edit does not authorize a toolchain migration. Propose a migration separately with its impact.

## Core Rules (Script and FullProject)

**Toolchain**

- JDK: the current LTS release (25 until the next LTS), set once as the Gradle toolchain in the version catalog; `options.release` matches it. Scripts run on the same JDK.
- Gradle wrapper, Kotlin DSL, every version in `gradle/libs.versions.toml`, `dependencyLocking` with committed lockfiles, and `repositoriesMode = FAIL_ON_PROJECT_REPOS`. Never Maven or Groovy DSL in a new project, never a globally installed Gradle.
- javac with `-Xlint:all -Werror`, plus Error Prone with NullAway in JSpecify mode and the extra checks in [project-setup.md](references/project-setup.md#buildgradlekts): every finding fails the build.
- google-java-format through Spotless owns layout; Checkstyle checks documentation, complexity, and naming only; ArchUnit enforces the architecture.
- JUnit 6 with AssertJ, jqwik for properties, JaCoCo for coverage, PIT for advisory mutation runs.
- Gradle tasks are the task runner: `./gradlew check` (never mutates, exactly what CI runs) and `./gradlew fix` must exist, and `check` must pass before delivery.
- Tool configuration lives in one conventional file per tool (`build.gradle.kts`, `config/checkstyle/checkstyle.xml`, `junit-platform.properties`); no duplicate or legacy configs.

**Layout**

- One top-level package per application, `<reverse-domain>.<app>` (`com.example.wordstats`); never the default package.
- Tests mirror the main package tree in `src/test/java`; shared fakes live in `src/testFixtures/java`.
- Divide by feature, never by technical role: one package for one feature, then a package per feature whose public types are its surface, then `core` and `adapters` subpackages inside a feature that grows, following any architecture standards the user has, as in [project-setup.md](references/project-setup.md#package-structure). ArchUnit enforces the direction.
- Every package has a `package-info.java` stating its purpose and annotated `@NullMarked`.

**Design**

- Classes for services, use cases, adapters, and the application boundary; collaborators through the constructor into `private final` fields. Records for values, validated in the compact constructor. Interfaces for ports.
- Classes are `final` unless designed for extension; members are as private as possible; utility classes have a private constructor.
- No mutable static state and no work in static initializers. Only the composition root (`Main`) builds concrete adapters, reads the environment, and owns `System.out`, `System.err`, and `System.exit`.
- Guard clauses first; at most 3 levels of nesting and cyclomatic complexity 10 (enforced).

**Typing and nulls**

- Everything is non-null by default (`@NullMarked`); mark the exceptions `@Nullable` and let NullAway prove the rest.
- No raw types, unchecked casts without a proof comment, or `Object` parameters standing in for a type. Prefer sealed interfaces with records and exhaustive `switch` over flags and `instanceof` chains.
- Return empty collections, never `null`; `Optional` only as a return type.
- Decode external input (arguments, JSON, environment, files) into validated records at the boundary.

**Documentation and comments**

- Every class, record, interface, constructor, and method has a Javadoc comment, private ones included (enforced): one sentence by default; `@param`, `@return`, `@throws` as doclint requires.
- Short comments as logical headers for blocks; inline comments only for surprising behaviour, workarounds, and deliberate rule exceptions.

**Errors and output**

- Expected failures extend one checked `AppException` base; programming errors stay unchecked (`IllegalArgumentException`, `IllegalStateException`). Wrap with the cause; never catch `Exception` or `Throwable` outside the entry point, never swallow.
- Program output goes to an injected `PrintWriter`; diagnostics go to stderr or a logger. No `System.out` outside the composition root (enforced).

## Procedure

1. Pick the mode and target ([modes.md](references/modes.md)); for an existing repository, read its build first.
2. **FullProject:** scaffold with the files in [project-setup.md](references/project-setup.md), then `./gradlew dependencies --write-locks`.
3. **Script:** write `Name.java` and run `java Name.java` ([modes.md](references/modes.md#script)).
4. Write code following [code-standards.md](references/code-standards.md); for new files, copy skeletons from [templates.md](references/templates.md).
5. Write tests following [testing.md](references/testing.md).
6. Verify: `./gradlew fix`, then `./gradlew check`. Fix every finding; never weaken a config to pass. For applications, also run the installed distribution ([cli.md](references/cli.md#verification)).

## References

| Read | When |
| --- | --- |
| [references/modes.md](references/modes.md) | Choosing a mode or target; writing a OneOff or Script |
| [references/project-setup.md](references/project-setup.md) | Creating or reconfiguring a Gradle project: toolchain, catalog, layout, package structure, compiler, Error Prone, Spotless, Checkstyle, JUnit, JaCoCo, PIT, ArchUnit, tasks |
| [references/code-standards.md](references/code-standards.md) | Writing or reviewing code: design, nulls, naming, errors, logging, Javadoc, side effects |
| [references/cli.md](references/cli.md) | Building a command-line interface or entry point |
| [references/testing.md](references/testing.md) | Writing or reviewing tests, fakes, suites beyond unit tests, coverage, mutation |
| [references/templates.md](references/templates.md) | Writing the first source and test files of a new project: copy-paste skeletons |
| [references/architecture-test.md](references/architecture-test.md) | Adding the ArchUnit test, in a new project or with new gates in an existing one |
| [references/profiles.md](references/profiles.md) | Kotlin, multi-module builds with convention plugins, existing Maven builds |
| [references/android.md](references/android.md) | Android apps: modules, Lint, Compose, Robolectric, device tests, releases, installers |
| [references/ci.md](references/ci.md) | GitHub Actions for Gradle and Android: jobs, caching, Build Scans, reports, installer tests |

## Scope

**In scope:** Java single-file programs, CLIs, libraries, services, Gradle builds, Kotlin and Android projects, refactors, packaging, testing.

**Owned elsewhere:** repository baseline (root files, `docs/` tree, CI policy, releases), quality-gate policy, language-agnostic architecture and package layout, documentation style, and test design and required test gates follow any standards the user has for those subjects. This skill supplies the JVM tools and mappings for them and stands alone when none exist.

**Out of scope unless requested:** framework-specific conventions (Spring, Quarkus, Micronaut) beyond keeping them in adapters and the composition root, GraalVM native images, and application servers.

User requirements override these defaults unless they break a core rule above; when they do, say so and ask.

## Trade-offs

When ambiguous, choose the left side:

- Maintainability over brevity
- Compiler-proven nullness and types over runtime checks
- Small final classes with constructor injection over inheritance and frameworks
- Tooling-enforced rules over instruction-only rules
- Failing loudly over guessing
