# Profiles

Variations on the base FullProject in [project-setup.md](project-setup.md). The core rules and gates stay the same; only the tools filling each slot change.

## Kotlin

Kotlin JVM projects keep the Gradle layout, toolchain, catalog, locking, ArchUnit rules, test fixtures, and `check`/`fix` tasks, and swap the Java-only tools:

| Slot | Java | Kotlin |
| --- | --- | --- |
| Compiler strictness | `-Xlint:all -Werror`, Error Prone | `allWarningsAsErrors`, `progressiveMode`, `explicitApi()` in libraries (not tests or the app) |
| Nullness | NullAway with JSpecify | The type system; `-Xjsr305=strict` and JSpecify for Java interop |
| Formatter | google-java-format through Spotless | ktlint (`org.jlleitschuh.gradle.ktlint`), `ktlint_official` style via `.editorconfig` |
| Linter, complexity, documentation | Error Prone, Checkstyle | detekt with `buildUponDefaultConfig = true` and the deviations below |
| Coverage | JaCoCo | Kover (`koverVerify` with line and branch bounds) |
| Architecture | ArchUnit | ArchUnit (reads Kotlin bytecode) or Konsist |
| Tests | JUnit, AssertJ, jqwik | JUnit with backtick sentence names, AssertJ or kotlin.test, Kotest property testing |
| Coroutines | Executors | Injected `CoroutineDispatcher`; `kotlinx-coroutines-test` with `runTest`; Turbine for flows |

Compatibility: detekt runs its own Kotlin compiler, so each detekt release supports one Kotlin version; check detekt's compatibility table before upgrading Kotlin, and upgrade Kotlin, detekt, Gradle, and the JDK together. As of December 2026 the stable detekt line (1.23.8) supports only Kotlin 2.0.21, while detekt 2.0.0-alpha.8 is the release built for Kotlin 2.5.0, Gradle 9.9.4, and JDK 25. Use the detekt release whose table row matches your Kotlin version, and record the reason beside a pre-release pin in the catalog; holding Kotlin two years back is the worse trade. Never run two Kotlin compiler versions in one build.

Verified together (December 2026): Kotlin 2.5.0 (`kotlin("jvm")`), detekt 2.0.0-alpha.8 (plugin id `dev.detekt`), ktlint Gradle plugin 15.0.1 with ktlint 1.8.0 (set `ktlint { version = "1.8.0" }`; the plugin's default is older), Kover 0.9.11, JUnit 6.1.3, JDK 25, Gradle 9.9.4. `allWarningsAsErrors` (a deprecated call), `explicitApi()`, detekt's documentation, nesting, and unused-variable rules, ktlint, and `koverVerify` each failed the build on a deliberate violation.

```kotlin
import kotlinx.kover.gradle.plugin.dsl.CoverageUnit

kotlin {
    jvmToolchain(25)
    explicitApi() // libraries only
    compilerOptions {
        allWarningsAsErrors = true
        progressiveMode = true
    }
}

detekt {
    buildUponDefaultConfig = true
    config.setFrom("config/detekt/detekt.yml")
}

kover {
    reports {
        verify {
            rule {
                bound {
                    minValue = 90
                    coverageUnits = CoverageUnit.LINE
                }
                bound {
                    minValue = 90
                    coverageUnits = CoverageUnit.BRANCH
                }
            }
        }
    }
}

// detektMain and detektTest add type resolution, which rules such as UnusedVariable need.
tasks.check { dependsOn(tasks.koverVerify, "detektMain", "detektTest") }
```

`config/detekt/detekt.yml` holds only deliberate deviations, each with its reason:

```yaml
comments:
  # Documentation presence is a required gate.
  UndocumentedPublicClass:
    active: true
  UndocumentedPublicFunction:
    active: true
complexity:
  # Shared limits: nesting 3, cyclomatic complexity 10.
  NestedBlockDepth:
    allowedDepth: 3
  CyclomaticComplexMethod:
    allowedComplexity: 10
style:
  # ktlint owns layout.
  MaxLineLength:
    active: false
```

Kotlin 2.5 did not report an unused local variable as a compiler warning in the fixture; `detektMain` did, which is why the type-resolving tasks are part of `check`.

- Every detekt exclusion carries a comment with its reason ("Composables are PascalCase").
- Documentation uses KDoc; `explicitApi()` forces visibility modifiers and return types on the public API.

## Multi-Module Builds

When features become Gradle modules (the Units stage):

- Name modules `<root>-<feature>` and keep directories flat and equal to the module name (`word-stats-stats/`, not `features/stats/`). Split a large feature into `<root>-<feature>-core` and `<root>-<feature>-<technology>` adapter modules; add `<root>-app` for the composition root and `<root>-shared` for shared code.
- Each module owns one package derived from its name: `word-stats-stats-core` → `com.example.wordstats.stats.core`. No module's package contains another module's classes.
- Gradle dependencies encode the dependency rule: a feature's adapters depend on its core; other modules depend only on a feature's API module; `<root>-shared` depends on no feature. Use `api` only for types that appear in a module's public signatures.
- Fakes stay in each feature's `testFixtures` source set; consumers use `testImplementation(testFixtures(project(":word-stats-stats-core")))`.
- Keep `ArchitectureTest` (in `<root>-app` or a `<root>-architecture-tests` module) for the rules Gradle cannot express: naming, cycles inside a module, and the no-I/O core.

### Convention plugins

All build policy moves into convention plugins in an included build, so module build files declare only what is unique:

```text
<root>-build-logic/                  included build (settings: includeBuild("<root>-build-logic"))
└── src/main/kotlin/
    ├── <root>.java-library.gradle.kts      toolchain, compiler flags, Error Prone, Spotless, Checkstyle, JaCoCo, JUnit
    ├── <root>.java-application.gradle.kts  java-library plus application and installDist
    └── <root>.mutation.gradle.kts          PIT with per-module settings
```

- Plugin libraries are `implementation` dependencies of the build-logic project, with versions from the shared catalog; module builds apply `id("<root>.java-library")` with no version.
- Expose per-module settings through a small extension with conventions as defaults (for example `minimumLineCoverage`), and require a comment beside any lowered value.
- Register an aggregate `verifyAll` task only if `check` across modules is not enough; `./gradlew check` at the root already runs every module's gates.
- Turn on `TYPESAFE_PROJECT_ACCESSORS` and keep `repositoriesMode = FAIL_ON_PROJECT_REPOS`.

## Existing Maven Builds

Keep Maven in a repository that uses it; map the same slots:

| Slot | Maven |
| --- | --- |
| Toolchain | `maven.compiler.release`, Maven Wrapper (`mvnw`), `maven-enforcer-plugin` requiring the JDK and Maven versions |
| Compiler and Error Prone | `maven-compiler-plugin` with `-Xlint:all -Werror` and Error Prone plus NullAway in `annotationProcessorPaths` |
| Formatter | `spotless-maven-plugin` with google-java-format, `check` bound to `verify` |
| Checkstyle | `maven-checkstyle-plugin` with the same `checkstyle.xml`, `failOnViolation` and `violationSeverity=warning` |
| Coverage | `jacoco-maven-plugin` `check` goal with the same limits |
| Mutation | `pitest-maven` (advisory) |
| Single check | `./mvnw verify`; a `fix` profile or `./mvnw spotless:apply` |

Propose a Gradle migration only as a separate change with its impact.
