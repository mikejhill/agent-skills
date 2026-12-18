# Testing

JUnit standards for FullProject. Test design (one behaviour per test, naming, boundaries, test data, anti-patterns) and the required test gates follow any standards the user has for those subjects; this file covers how to apply them on the JVM. Where none exist, the rules below stand alone. Android suites are in [android.md](android.md#testing).

## Layout

```text
src/
├── test/java/com/example/wordstats/
│   ├── ArchitectureTest.java            # Boundaries for every feature
│   ├── stats/core/SummarizeTextTest.java    # Mirrors main: same package, so package-private is reachable
│   ├── stats/adapters/FileTextSourceTest.java  # Real technology: @TempDir, local servers
│   └── cli/ApplicationTest.java         # The real parser with captured writers
├── test/resources/junit-platform.properties
└── testFixtures/java/com/example/wordstats/stats/InMemoryTextSource.java   # Fakes, shared by every suite
```

## Rules

- One test class per class under test, `<Class>Test`, in the same package. Method names are camelCase sentences stating the behaviour (`reportsAMissingText`); Kotlin uses backtick sentences.
- Every public class and method has tests for:
    1. the success path,
    2. each documented error (`assertThatThrownBy(...).isInstanceOf(TextUnavailableException.class).hasMessage(...)`),
    3. boundaries (empty, zero, one, maximum, absent).
- `@ParameterizedTest` with `@CsvSource` or `@MethodSource` when the same logic runs over 3+ inputs; jqwik `@Property` for invariants over generated input.
- Arrange / Act / Assert, separated by blank lines. AssertJ for every assertion; never `assertTrue(a.equals(b))`.
- Test through public or package-private APIs; never reflect into private members.
- Fake ports with small in-memory classes in `src/testFixtures`, honouring the port's contract and errors. Use Mockito only for a boundary without a port, with `MockitoExtension` (strict stubs, reset after each test).
- Deterministic: no real network, sleeps, wall clock, or default time zone. Inject `Clock` (`Clock.fixed`) and seeds; tests run in random order.
- File-system tests use JUnit's `@TempDir`; integration tests with real services use Testcontainers in their own source set.
- No `@Disabled` without a reason string naming the condition; prefer `@EnabledOnOs`, `@EnabledIfEnvironmentVariable`, or an assumption that names the missing tool.
- Guard tests that could pass vacuously: the architecture test asserts it scanned a minimum number of classes; a corpus test asserts how many samples it read.

## Gates in `check`

| Gate | How |
| --- | --- |
| Suite passes | `./gradlew test`; Gradle fails a test task that discovers no tests |
| Coverage | JaCoCo line and branch ≥ 90%, composition root excluded (`jacocoTestCoverageVerification`) |
| Random order | `junit-platform.properties` randomizes class and method order; the build prints the seed; `-PtestSeed=<seed>` replays it |
| Strict discovery | `junit.platform.discovery.issue.severity.critical=WARNING` fails the run on invalid test methods or configuration |
| No leaks | Fakes are new per test instance (JUnit creates one instance per method); `@TempDir` cleans up; `MockitoExtension` resets mocks |
| Boundaries | `ArchitectureTest` runs with the unit tests |

## Beyond Unit Tests

| Suite | Tool | Where it runs |
| --- | --- | --- |
| Integration | Testcontainers, `jvm-test-suite` source set `integrationTest` | Own task and CI job |
| Migration | Flyway or Liquibase against a container; every schema upgrade keeps data | Integration suite |
| End to end | The `installDist` output driven as a process | Own task and CI job, before releases |
| Performance | JMH benchmarks (informational); `@Tag("performance")` budget tests, best of several batches, excluded from `test` | Own task |
| Mutation | PIT: `./gradlew pitest`; scheduled full runs, advisory runs on changed classes | Never a merge gate |
| Corpus | Parameterized tests over a shared, anonymized sample set in its own dependency-free module or test resource | With unit tests |

### Mutation

- Target the feature packages; exclude the composition root and performance tests.
- Kotlin: add `avoidCallsTo` for `kotlin.jvm.internal`, `kotlin.ResultKt`, and coroutine internals, which yield equivalent mutants.
- A score below the agreed floor opens a work item; review surviving mutants and add tests, never lower the floor to pass.

### Corpus

For classification or parsing logic:

- One expectation per sample, recording category, expected result, and origin, plus a note when the expectation is a known trade-off.
- Every misclassified real example becomes a corpus entry before the fix lands.
- Anonymize real samples (names replaced, numbers zeroed or replaced with unassigned ranges, tracking-link paths removed) and use fictional people and organisations for anything published. Guard anonymization structurally ("every five-digit number is 00000"), never with hashes of the redacted values, which low-entropy data makes reversible.
