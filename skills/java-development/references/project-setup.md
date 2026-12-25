# Project Setup

The configuration below is a working Gradle project: it was built with `./gradlew check` on the versions shown, and every gate was shown to fail on a deliberate violation. Copy it, then rename the package and project.

## Bootstrap

1. Write `settings.gradle.kts` from this page and an empty `build.gradle.kts`: Gradle refuses to run any task, `wrapper` included, in a directory with no build.
2. Install the current JDK LTS (or let the toolchain resolver download it) and any Gradle 9 to bootstrap the wrapper once: `gradle wrapper --gradle-version <latest> --distribution-type bin`. From then on use only `./gradlew`.
3. Write `gradle/libs.versions.toml`, `gradle.properties`, `build.gradle.kts`, `config/checkstyle/checkstyle.xml`, `.editorconfig`, `.gitattributes`, and `.gitignore` from this page.
4. Add the architecture test ([architecture-test.md](architecture-test.md)). For a new project, add sources and tests from [templates.md](templates.md) too; an existing project keeps its own.
5. Record the resolved versions: `./gradlew dependencies --write-locks`, and commit `gradle.lockfile` and `settings-gradle.lockfile`.
6. `./gradlew fix`, then `./gradlew check`.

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

`ArchitectureTest` checks these rules on every `./gradlew check`. Its rules match any feature package by pattern and allow packages that do not exist yet, so a flat project passes and adding a feature needs no rule change ([architecture-test.md](architecture-test.md)).

## settings.gradle.kts

```kotlin
plugins {
    // Downloads the toolchain JDK when no matching one is installed.
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

rootProject.name = "word-stats"

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories { mavenCentral() }
}
```

## gradle/libs.versions.toml

```toml
[versions]
java = "25"
checkstyle = "14.5.0"
errorprone = "2.54.0"
google-java-format = "2.0.0"
jacoco = "0.8.16"
junit = "6.1.3"
nullaway = "0.14.4"
pitest = "1.31.0"

[libraries]
archunit = { module = "com.tngtech.archunit:archunit-junit5", version = "1.5.1" }
assertj = { module = "org.assertj:assertj-core", version = "3.27.7" }
errorprone-core = { module = "com.google.errorprone:error_prone_core", version.ref = "errorprone" }
jqwik = { module = "net.jqwik:jqwik", version = "1.10.2" }
jspecify = { module = "org.jspecify:jspecify", version = "1.0.1" }
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
junit-platform-launcher = { module = "org.junit.platform:junit-platform-launcher" }
nullaway = { module = "com.uber.nullaway:nullaway", version.ref = "nullaway" }
picocli = { module = "info.picocli:picocli", version = "4.7.7" }
pitest-junit5 = { module = "org.pitest:pitest-junit5-plugin", version = "1.2.3" }

[plugins]
errorprone = { id = "net.ltgt.errorprone", version = "5.2.0" }
pitest = { id = "info.solidsoft.pitest", version = "1.19.0" }
spotless = { id = "com.diffplug.spotless", version = "8.12.0" }
```

## gradle.properties

```properties
org.gradle.caching=true
org.gradle.configuration-cache=true
org.gradle.parallel=true
```

Do not set `org.gradle.warning.mode=fail` while a plugin in the build uses deprecated Gradle API (the PIT plugin does, as of 1.19.0); review `--warning-mode all` output when upgrading Gradle instead.

## build.gradle.kts

```kotlin
import net.ltgt.gradle.errorprone.errorprone

plugins {
    application
    checkstyle
    jacoco
    `java-test-fixtures`
    alias(libs.plugins.errorprone)
    alias(libs.plugins.pitest)
    alias(libs.plugins.spotless)
}

group = "com.example"
version = "0.1.0"

java {
    toolchain { languageVersion = JavaLanguageVersion.of(libs.versions.java.get()) }
}

// Every resolved version, transitive ones included, is recorded in gradle.lockfile.
dependencyLocking { lockAllConfigurations() }

application {
    mainClass = "com.example.wordstats.Main"
}

dependencies {
    implementation(libs.picocli)
    implementation(libs.jspecify)
    errorprone(libs.errorprone.core)
    errorprone(libs.nullaway)

    testFixturesImplementation(libs.jspecify)
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
    testImplementation(libs.assertj)
    testImplementation(libs.jqwik)
    testImplementation(libs.archunit)
    testRuntimeOnly(libs.junit.platform.launcher)
}

// Compiler: every lint warning and every Error Prone finding fails the build.
tasks.withType<JavaCompile>().configureEach {
    options.release = libs.versions.java.get().toInt()
    options.encoding = "UTF-8"
    options.compilerArgs.addAll(listOf("-Xlint:all", "-Werror", "-parameters", "-Xdoclint:all,-missing"))
    options.errorprone {
        disableWarningsInGeneratedCode = true
        // Default checks plus these off-by-default ones; -Werror fails on any warning.
        error(
            "NullAway",
            "CatchingUnchecked",
            "ConstantPatternCompile",
            "FieldCanBeFinal",
            "InterfaceWithOnlyStatics",
            "InterruptedExceptionSwallowed",
            "MethodCanBeStatic",
            "MissingDefault",
            "MixedArrayDimensions",
            "MultipleTopLevelClasses",
            "MultiVariableDeclaration",
            "PackageLocation",
            "PrivateConstructorForUtilityClass",
            "RedundantOverride",
            "RedundantThrows",
            "ReturnsNullCollection",
            "SystemExitOutsideMain",
            "SystemOut",
            "ThrowSpecificExceptions",
            "UngroupedOverloads",
            "UnnecessaryDefaultInEnumSwitch",
            "UnusedException",
        )
        option("NullAway:OnlyNullMarked", "true")
        option("NullAway:JSpecifyMode", "true")
    }
}

checkstyle {
    toolVersion = libs.versions.checkstyle.get()
    maxWarnings = 0
}

spotless {
    java {
        target("src/*/java/**/*.java")
        googleJavaFormat(libs.versions.google.java.format.get())
        removeUnusedImports()
        forbidWildcardImports()
    }
    kotlinGradle {
        target("*.gradle.kts")
        ktlint()
    }
}

tasks.jar {
    manifest { attributes("Implementation-Version" to project.version) }
}

tasks.test {
    useJUnitPlatform()
    // Random order with a reported seed; reproduce a failure with -PtestSeed=<seed>.
    val requestedSeed = providers.gradleProperty("testSeed")
    inputs.property("testSeed", requestedSeed.orElse("random"))
    // Without a requested seed, every run is a new order: never up to date, never from the cache.
    outputs.upToDateWhen { requestedSeed.isPresent }
    outputs.cacheIf { requestedSeed.isPresent }
    doFirst {
        val seed = requestedSeed.getOrElse(kotlin.random.Random.nextLong().toString())
        (this as Test).systemProperty("junit.jupiter.execution.order.random.seed", seed)
        logger.lifecycle("Test order seed: $seed")
    }
    finalizedBy(tasks.jacocoTestReport)
}

jacoco { toolVersion = libs.versions.jacoco.get() }

// Coverage: the composition root is the only exclusion.
val coverageExclusions = listOf("com/example/wordstats/Main.class")

tasks.jacocoTestReport {
    classDirectories.setFrom(files(classDirectories.files.map { fileTree(it) { exclude(coverageExclusions) } }))
    reports { xml.required = true }
}

tasks.jacocoTestCoverageVerification {
    dependsOn(tasks.test)
    classDirectories.setFrom(tasks.jacocoTestReport.map { it.classDirectories })
    violationRules {
        rule {
            limit {
                counter = "LINE"
                minimum = "0.90".toBigDecimal()
            }
            limit {
                counter = "BRANCH"
                minimum = "0.90".toBigDecimal()
            }
        }
    }
}

tasks.javadoc {
    (options as StandardJavadocDocletOptions).addBooleanOption("Xwerror", true)
}

tasks.check {
    dependsOn(tasks.jacocoTestCoverageVerification, tasks.javadoc)
}

tasks.register("fix") {
    group = "verification"
    description = "Applies the formatter and nothing else."
    dependsOn(tasks.spotlessApply)
}

// Mutation testing is advisory: run it on demand or on a schedule, never in check.
pitest {
    pitestVersion = libs.versions.pitest.get()
    junit5PluginVersion = libs.pitest.junit5.get().version
    targetClasses = setOf("com.example.wordstats.*")
    excludedClasses = setOf("com.example.wordstats.Main")
    threads = 2
    outputFormats = setOf("HTML", "XML")
    timestampedReports = false
}
```

Notes:

- **Error Prone** runs its default checks; `-Werror` turns its warnings into errors. The listed off-by-default checks add output discipline (`SystemOut`, `SystemExitOutsideMain`), immutability (`FieldCanBeFinal`), and error handling. Do not use `allDisabledChecksAsWarnings`: it enables contradictory experimental checks (for example `Java8ApiChecker`).
- **NullAway** checks only `@NullMarked` code (`OnlyNullMarked`), so every `package-info.java` carries `@NullMarked`.
- **doclint** (`-Xdoclint:all,-missing`) rejects malformed Javadoc at compile time; Checkstyle owns missing Javadoc, including private members; `javadoc -Xwerror` fails on anything the generator warns about, such as an undocumented default constructor.
- **Coverage**: JaCoCo line and branch at 90%, excluding only the composition root. Mostly-UI or orchestration code may set a lower floor (not below 70%) with the reason beside it.
- **Random order**: `junit-platform.properties` randomizes class and method order; Gradle prints the seed, and `-PtestSeed=<seed>` replays an order (without `-PtestSeed`, tests never come from the up-to-date check or the build cache, so every run tries a new order).
- **Mutation**: `./gradlew pitest` writes `build/reports/pitest/`; it never runs in `check`.

## config/checkstyle/checkstyle.xml

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<!-- Documentation, complexity, and naming only: google-java-format owns layout. -->
<module name="Checker">
  <property name="severity" value="error"/>
  <module name="SuppressWarningsFilter"/>
  <module name="JavadocPackage"/>
  <module name="TreeWalker">
    <module name="SuppressWarningsHolder"/>
    <!-- Documentation presence -->
    <module name="MissingJavadocType">
      <property name="scope" value="private"/>
    </module>
    <module name="MissingJavadocMethod">
      <property name="scope" value="private"/>
      <property name="allowMissingPropertyJavadoc" value="true"/>
      <property name="allowedAnnotations" value="Override, Test, ParameterizedTest, Property, ArchTest"/>
      <property name="tokens" value="METHOD_DEF, CTOR_DEF, ANNOTATION_FIELD_DEF, COMPACT_CTOR_DEF"/>
    </module>
    <module name="JavadocMethod"/>
    <module name="InvalidJavadocPosition"/>
    <!-- Complexity -->
    <module name="CyclomaticComplexity">
      <property name="max" value="10"/>
    </module>
    <module name="NestedIfDepth"><property name="max" value="2"/></module>
    <module name="NestedForDepth"><property name="max" value="2"/></module>
    <module name="NestedTryDepth"><property name="max" value="1"/></module>
    <!-- Naming -->
    <module name="TypeName"/>
    <module name="MethodName"/>
    <module name="ConstantName"/>
    <module name="LocalVariableName"/>
    <module name="MemberName"/>
    <module name="ParameterName"/>
    <module name="PackageName">
      <property name="format" value="^[a-z]+(\.[a-z][a-z0-9]*)*$"/>
    </module>
    <module name="AbbreviationAsWordInName"/>
    <!-- Design -->
    <module name="AvoidStarImport"/>
    <module name="IllegalCatch"/>
    <module name="FinalClass"/>
    <module name="HideUtilityClassConstructor"/>
    <module name="OneTopLevelClass"/>
  </module>
</module>
```

Checkstyle never checks layout: google-java-format owns it. Suppress a finding with `@SuppressWarnings("checkstyle:<CheckName>")` and a same-line reason.

## src/test/resources/junit-platform.properties

```properties
# Random order, with the seed logged, so hidden order dependence fails.
junit.jupiter.testmethod.order.default=org.junit.jupiter.api.MethodOrderer$Random
junit.jupiter.testclass.order.default=org.junit.jupiter.api.ClassOrderer$Random
# Discovery problems (bad signatures, unknown config) fail the run.
junit.platform.discovery.issue.severity.critical=WARNING
```

## .editorconfig, .gitattributes, .gitignore

```ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true

[*.{kt,kts}]
ktlint_code_style = intellij_idea
```

```text
* text=auto eol=lf
*.bat text eol=crlf
*.cmd text eol=crlf
gradlew text eol=lf
*.jar binary
```

```text
.gradle/
build/
hs_err_pid*.log
replay_pid*.log
.jqwik-database
```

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
