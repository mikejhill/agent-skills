# java-development

Java and JVM standards for snippets, single-file programs, libraries, CLIs, services, and Android apps. One predefined toolset on the current JDK LTS and Gradle, packages divided by feature, strict compiler, nullness, documentation, and architecture rules enforced by the build, and one reproducible `./gradlew check`.

## Use

Loads automatically when the agent writes, refactors, or reviews Java or Kotlin, or sets up a Gradle or Android project. Examples:

- "Create a Java CLI that summarizes log files."
- "Add a storage adapter to the orders feature."

In existing repositories the agent keeps the current build tool and tooling unless you ask for a migration.

## Requirements

- Python 3.10 or later for the script that creates a new project. Without it, the agent writes the files itself.
- A JDK (current LTS) and the project's Gradle wrapper. Every other tool is resolved by Gradle. Android projects need the Android SDK and an emulator for device tests.

## Results

New projects get a Gradle wrapper with a version catalog and lockfiles, feature packages with `package-info.java`, Error Prone with NullAway, google-java-format, Checkstyle documentation and complexity rules, ArchUnit boundaries, JUnit 6 tests in random order with a 90% line and branch coverage floor, and `./gradlew check` covering all of it.

## Security and side effects

- Device and destructive tests run only on emulators, never on a personal device.
- The agent never accepts third-party terms (such as Build Scans), publishes, or pushes for you. Each such choice is a repository variable you set.
