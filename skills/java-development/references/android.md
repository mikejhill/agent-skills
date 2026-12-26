# Android

Android apps follow the Kotlin profile ([profiles.md](profiles.md#kotlin)) and multi-module builds ([profiles.md](profiles.md#multi-module-builds)) with the additions below. These versions and practices were not re-verified with the rest of this skill; check the Android Gradle Plugin release notes and the Kotlin and detekt compatibility tables before pinning.

## Modules

Divide by feature first; Android's own conventions use "feature module" for UI modules, so say which meaning a project uses.

| Module | Holds | Depends on |
| --- | --- | --- |
| `<root>-<feature>-core` | Domain values, aggregates, use cases, and ports; pure Kotlin or Java, no Android | `<root>-shared` |
| `<root>-<feature>-<technology>` | Adapters: `-room`, `-sms`, `-notifications`; one technology each | Its feature's core |
| `<root>-<feature>-ui` | Compose screens and view models | Its feature's core |
| `<root>-shared` | Value types and errors two or more features use | Nothing in the project |
| `<root>-testing` | Test harness wiring the application layer like production | Feature cores and their test fixtures |
| `<root>-app` | The composition root (`AppContainer`, manual constructor injection) and the manifest | Everything |
| `<root>-architecture-tests` | Konsist or ArchUnit rules | Everything, test scope |

- Module directories are flat and equal the module name. Each module owns one package derived from its name; `namespace` equals that package; `applicationId` may differ.
- Adapters never depend on each other or on UI. Features use each other only through their core module's public API.
- The architecture test maps each file's path to its module, checks its package, checks that no module's package contains another's, and fails if it scanned suspiciously few files.
- Prefer manual constructor injection in `AppContainer` until the graph is genuinely large; give it constructor seams for what tests must replace.

## Build

- Convention plugins `<root>.android.library`, `<root>.android.application`, and `<root>.android.compose` set compile, min, and target SDK from the catalog, strict Lint, Robolectric dependencies, and capped test forks.
- Android Lint: `warningsAsErrors`, `abortOnError`, `checkDependencies`; disable only date-dependent checks (newer versions available, old target API), each with a comment.
- Compose: the Compose compiler plugin, the BOM, and UI-test dependencies including the accessibility-checks artifact.
- Privacy guarantees get a test: for example, assert the merged manifest requests no `INTERNET` permission, and use `tools:node="remove"` so a library cannot merge it back in.
- When two libraries conflict, fix it with the smallest local change and a comment naming the conflict.

## Testing

| Kind | Where | Runner |
| --- | --- | --- |
| Unit and use case | `-core` modules | JUnit with fakes; Turbine for flows |
| Integration and migration | `-room` and other storage adapters | Robolectric; Room `MigrationTestHelper`, schemas exported and committed |
| Adapter | `-<technology>` modules | Robolectric with real framework objects; put the radio, clock, or OS behind a small interface where a shadow cannot emulate it |
| UI | `-ui` modules | Compose UI tests on Robolectric with `enableAccessibilityChecks()` |
| UX journey | `-ui` modules | Compose UI tests with real view models and the harness |
| End to end | `-app/src/androidTest` | Emulator, real adapters, side effects recorded |

Robolectric needs JUnit 4 (with the vintage engine); name those tests in camelCase sentences.

### Running device tests safely

- **Never on a personal device.** Device tasks run on every connected device by default; target an emulator explicitly with `ANDROID_SERIAL=emulator-5554`, and say so in the docs.
- **Destructive tests refuse real hardware.** Tests that toggle dark mode, demo mode, notifications, or permissions check `ro.kernel.qemu`, restore the state they change, and use an in-memory database and recorded side effects.
- **Cap parallel forks.** Robolectric JVMs are large; one fork per module is enough because modules already run in parallel.
- **Exclude opt-in suites** (such as a media-capture tour) with runner arguments (`notClass=…`), and give them a dedicated task (`class=…`).
- **Collect device output with TestStorage** (`useTestStorageService=true`, `androidTestUtil(test-services)`).
- Guard version-specific steps by API level, in scripts and tests (`POST_NOTIFICATIONS` does not exist before API 33); the minSdk emulator leg catches these.

## Releases and Distribution

- Signing comes from an ignored `keystore.properties` locally or environment variables in CI; without either, release builds stay unsigned.
- A tag-triggered workflow verifies, builds, signs, checksums, and attaches the artifacts, and regenerates documentation media.
- Generate screenshots and animations from the real app with a scripted instrumented tour and an assembler that writes `docs/media/`; never hand-edit them.
- Never accept third-party terms, publish, or push on the user's behalf; put each such choice behind a repository variable the owner sets.

### Installer scripts

Ship installer scripts for end users in both bash and PowerShell that:

- ask before every step, and answer "no" when there is no terminal;
- take the same commands in both (install, update, setup, status, pair, uninstall), plus `--yes`, `--dry-run`, and device selection;
- refuse to guess when several devices are connected, and refuse any serial that is not `emulator-*` in tests;
- require checksums by default (`--allow-unverified` to override);
- fail with friendly errors that say what to check.

Test them as product code against a fake `adb` and a fake release server on every OS and shell they claim to support ([ci.md](ci.md#6-testing-scripts-and-installers)).

## Repository Hygiene

- Ignore build outputs, `local.properties`, keystores, and JVM crash dumps (`hs_err_pid*.log`, `replay_pid*.log`), which leak local paths.
- Keep docs and test data generic: no personal devices, accounts, names, or local paths; anonymize real samples ([testing.md](testing.md#corpus)).
