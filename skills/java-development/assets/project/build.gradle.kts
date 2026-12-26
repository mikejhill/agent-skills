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
