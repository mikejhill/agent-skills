# Project Setup

How to create and configure a FullProject. The files are a working Gradle project: `./gradlew check` passes on the versions shown, and every gate was shown to fail on a deliberate violation.

**Contents:** [Bootstrap](#bootstrap), [Toolset](#toolset), [Repository Layout](#repository-layout), [Package Structure](#package-structure), [Configuration Files](#configuration-files), [Tasks](#tasks), [Tools by Suite](#tools-by-suite), [Verification](#verification)

## Bootstrap

Run the script as `SKILL.md` shows. A service uses the `cli` target. Then:

1. Merge each file listed under `kept` by hand. If a link places one outside the project, stop and ask the user: the next steps would write through that link.
2. Install the current JDK LTS (or let the toolchain resolver download it) and Gradle 9.1 or later, the first to run on JDK 25, to write the wrapper once: `gradle wrapper --gradle-version <latest> --distribution-type bin`. From then on use only `./gradlew`.
3. Record the resolved versions: `./gradlew dependencies --write-locks`, and commit `gradle.lockfile` and `settings-gradle.lockfile`.
4. Run `./gradlew fix`, which also repairs import order and line breaks that the new package changed, then `./gradlew check`.
5. Replace the sample feature `stats` with the real one, tests and fakes included. Keep the shape: `Main` wires, `cli` delivers, and each feature has a factory, ports, `core`, and `adapters`. Give every package, in main, tests, and test fixtures, a `package-info.java`.

With `--config-only`, `ArchitectureTest` expects at least three classes; lower `MINIMUM_CLASSES` for a smaller code base. Existing packages then need `@NullMarked` package files and Javadoc before `check` passes.

### Without the Script

Write the files from `assets/project/` yourself, and never overwrite an existing one. List the folder once, then read every file the target needs in one batch of parallel reads instead of one at a time. Include the dotfiles, which file searches often hide: `.gitignore`, `.gitattributes`, and `.editorconfig`. Replace `com.example.wordstats` (also as a path in folders and in `build.gradle.kts`), the group `com.example`, and `word-stats`. Then make the target's changes:

| Target | Changes |
| --- | --- |
| Library | No `Main.java`, its `package-info.java`, or `cli` packages. In `build.gradle.kts`, `java-library` replaces `application` and its block; `api(libs.jspecify)` replaces the picocli and JSpecify dependencies; drop `coverageExclusions`, both `classDirectories.setFrom` lines, and PIT's `excludedClasses`. No picocli in the catalog |
| Configuration only | From `src/`, only `ArchitectureTest.java`, its `package-info.java`, and `junit-platform.properties` |

## Toolset

| Slot | Tool | Version (Dec 2026) |
| --- | --- | --- |
| Runtime and compiler | JDK LTS through a Gradle toolchain | 25 |
| Build and task runner | Gradle wrapper, Kotlin DSL, version catalog, dependency locking | 9.9.4 |
| Toolchain download | `org.gradle.toolchains.foojay-resolver-convention` | 1.0.0 |
| Formatter | Spotless with google-java-format (Java) and ktlint (build scripts) | Spotless 8.12.0, google-java-format 2.0.0 |
| Linter | javac `-Xlint:all -Werror` plus Error Prone | Error Prone 2.54.0 (Gradle plugin `net.ltgt.errorprone` 5.2.0) |
| Null checker | NullAway in JSpecify mode, JSpecify annotations | NullAway 0.14.4, JSpecify 1.0.1 |
| Documentation, complexity, naming | Checkstyle, plus javac doclint and `javadoc -Xwerror` | 14.5.0 |
| Architecture boundaries | ArchUnit (JUnit 5+ engine) | 1.5.1 |
| Tests | JUnit Jupiter, AssertJ, jqwik | JUnit 6.1.3, AssertJ 3.27.7, jqwik 1.10.2 |
| Coverage | JaCoCo | 0.8.16 |
| Mutation (advisory) | PIT with `pitest-junit5-plugin`, Gradle plugin `info.solidsoft.pitest` | PIT 1.31.0, plugin 1.19.0, junit5 plugin 1.2.3 |
| CLI parsing | picocli | 4.7.7 |
| Dependency audit | GitHub dependency submission and dependency review ([ci.md](ci.md)) | Current major of each action |

Versions move: before pinning, look up the latest stable release in Maven Central or the Gradle Plugin Portal metadata, and check compatibility notes when the JDK or Gradle changes major version. Upgrade the JDK, Gradle, Error Prone, and JaCoCo together: each must support the class-file version the toolchain produces.

## Repository Layout

```text
<project>/
├── settings.gradle.kts          project name, repositories, toolchain resolver
├── build.gradle.kts             every gate; module-specific only
├── gradle.properties            build cache, configuration cache, parallel
├── gradle/libs.versions.toml    every version, library, and plugin
├── gradle/wrapper/              committed wrapper JAR and properties
├── gradlew, gradlew.bat
├── gradle.lockfile              resolved versions, written by --write-locks
├── settings-gradle.lockfile
├── config/checkstyle/checkstyle.xml
├── .editorconfig, .gitattributes, .gitignore
└── src/
    ├── main/java/com/example/wordstats/
    │   ├── Main.java            composition root
    │   ├── package-info.java
    │   ├── cli/                 delivery shell
    │   ├── shared/              code two or more features use
    │   └── stats/               a feature; its root package is its public surface
    │       ├── core/            domain values and use cases
    │       └── adapters/        port implementations
    ├── test/java/...            mirrors main; ArchitectureTest at the root package
    ├── test/resources/junit-platform.properties
    └── testFixtures/java/...    in-memory fakes, shared by test suites
```

### Placement Rules

- One application package (`<reverse-domain>.<app>`); everything lives under it.
- `Main` is the only class in the root package besides `package-info.java`.
- A feature's root package holds its public types: the values, ports, use-case interfaces, errors, and a factory other code uses. Everything under `core` and `adapters` is internal to the feature.
- Fakes of a feature's ports live in `src/testFixtures/java` in the same package as the port, so every suite (and other modules, through `testFixtures(project(...))`) can use them.

## Package Structure

Divide by feature, never by technical role at the top level; the stages and the dependency rule follow any architecture standards the user has. This is how they look in Java. Size the structure to the code; never create empty packages.

| Stage | Shape |
| --- | --- |
| Flat (one feature, a few classes) | All classes in the application package, one per responsibility: `TextStats`, `StatsService`, `FileTextSource`, `Main` |
| Features (a second capability, or ~10 classes) | One package per feature (`…stats`, `…report`), with public types as the surface and everything else package-private, which the compiler enforces. Beside them only the delivery shell (`…cli`, `…api`), `…shared`, and `Main` |
| Layers inside features (a feature with several adapters or ~10 classes) | That feature gets `core` and `adapters` subpackages. Java has no subpackage privacy, so their types are `public` and ArchUnit keeps them internal |
| Units | A feature becomes its own Gradle module (`<root>-stats`), built with convention plugins ([profiles.md](profiles.md#multi-module-builds)), when build time, reuse, or enforcement needs it |

- Never add top-level `controller`, `service`, `repository`, `model`, `dto`, `util`, or `common` packages.
- Inside a feature, dependencies point inward: `core` uses only its own feature (never its adapters), `shared`, JSpecify, and the JDK packages `java.lang`, `java.math`, `java.text`, `java.time`, and `java.util`; files, network, SQL, frameworks, and other features are adapter or composition-root territory. Adapters implement ports. Only the feature's factory and `Main` construct adapters.
- Other features, the delivery shell, and `Main` use a feature only through its root package. `shared` uses no feature. Nothing depends on `Main`. Features never form a cycle.
- Class names are nouns naming one responsibility (`FileTextSource`, `SummarizeText`); no `Utils`, `Helper`, or `Manager` classes.

`ArchitectureTest` checks these rules on every `./gradlew check`. Its rules match any feature package by pattern and allow packages that do not exist yet, so a flat project passes and adding a feature needs no rule change.

## Configuration Files

| File | Holds |
| --- | --- |
| [settings.gradle.kts](../assets/project/settings.gradle.kts) | Project name, repositories, toolchain resolver |
| [libs.versions.toml](../assets/project/gradle/libs.versions.toml) | Every version, library, and plugin |
| [gradle.properties](../assets/project/gradle.properties) | Build cache, configuration cache, parallel builds |
| [build.gradle.kts](../assets/project/build.gradle.kts) | Every gate and the `check` and `fix` tasks |
| [checkstyle.xml](../assets/project/config/checkstyle/checkstyle.xml) | Documentation, complexity, and naming rules |
| [junit-platform.properties](../assets/project/src/test/resources/junit-platform.properties) | Random test order; discovery problems fail the run |
| [ArchitectureTest.java](../assets/project/src/test/java/com/example/wordstats/ArchitectureTest.java) | Feature boundaries for any number of features |
| [.editorconfig](../assets/project/.editorconfig), [.gitattributes](../assets/project/.gitattributes), [.gitignore](../assets/project/.gitignore) | Line endings, ktlint style, and build output |

- **Error Prone** runs its default checks; `-Werror` turns its warnings into errors. The listed off-by-default checks add output discipline (`SystemOut`, `SystemExitOutsideMain`), immutability (`FieldCanBeFinal`), and error handling. Do not use `allDisabledChecksAsWarnings`: it enables contradictory experimental checks (for example `Java8ApiChecker`).
- **NullAway** checks only `@NullMarked` code (`OnlyNullMarked`), so every `package-info.java` carries `@NullMarked`.
- **doclint** (`-Xdoclint:all,-missing`) rejects malformed Javadoc at compile time; Checkstyle owns missing Javadoc, including private members; `javadoc -Xwerror` fails on anything the generator warns about, such as an undocumented default constructor.
- **Coverage**: JaCoCo line and branch at 90%, excluding only the composition root. Mostly-UI or orchestration code may set a lower floor (not below 70%) with the reason beside it.
- **Random order**: `junit-platform.properties` randomizes class and method order; Gradle prints the seed, and `-PtestSeed=<seed>` replays an order (without `-PtestSeed`, tests never come from the up-to-date check or the build cache, so every run tries a new order).
- **Mutation**: `./gradlew pitest` writes `build/reports/pitest/`; it never runs in `check`.
- **Checkstyle** never checks layout: google-java-format owns it. Suppress a finding with `@SuppressWarnings("checkstyle:<CheckName>")` and a same-line reason.
- **Gradle warnings**: do not set `org.gradle.warning.mode=fail` while a plugin in the build uses deprecated Gradle API (the PIT plugin does, as of 1.19.0); review `--warning-mode all` output when upgrading Gradle instead.

## Tasks

| Command | Runs |
| --- | --- |
| `./gradlew check` | Format check, compile with Error Prone and NullAway, Checkstyle, tests (with ArchUnit and properties), coverage verification, Javadoc. Never modifies files; CI runs exactly this |
| `./gradlew fix` | `spotlessApply` only |
| `./gradlew spotlessCheck` / `compileJava` / `checkstyleMain` / `test` / `jacocoTestCoverageVerification` / `javadoc` | One slot each, for fast feedback |
| `./gradlew test --tests '*ArchitectureTest'` | Boundaries only |
| `./gradlew pitest` | Mutation testing (advisory) |
| `./gradlew installDist` | Runnable distribution in `build/install/<name>/` |
| `./gradlew dependencies --write-locks` | Refresh lockfiles after a version change |

## Tools by Suite

| Suite | Tool | Where |
| --- | --- | --- |
| Unit and use case | JUnit Jupiter, AssertJ, fakes from `testFixtures` | `src/test/java` |
| Property | jqwik (`@Property`) on the JUnit Platform | `src/test/java` |
| Architecture | ArchUnit `@ArchTest` | `src/test/java/<root>/ArchitectureTest.java` |
| Integration with real services | Testcontainers (JUnit Jupiter extension), in a separate `integrationTest` source set via the `jvm-test-suite` plugin | Own task and CI job |
| End to end | The installed distribution (`installDist`) driven as a process | Own task and CI job |
| Performance | JMH (`me.champeau.jmh` plugin) for benchmarks; `@Tag("performance")` budget tests excluded from `test` | Own task; informational in CI |
| Mutation | PIT | Scheduled and on demand |

## Verification

Before delivering a FullProject:

1. `./gradlew fix`, then `./gradlew check` passes with no warnings in the output.
2. For applications: `./gradlew installDist`, then run `build/install/<name>/bin/<name>` with valid input (exit 0), unreadable input (exit 1), and invalid arguments (exit 2).
3. For libraries: `./gradlew javadoc` and inspect the public API surface for leaked internals.
4. `git status` shows the lockfiles committed and no build output tracked.
