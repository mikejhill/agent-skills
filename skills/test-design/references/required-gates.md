# Required Gates

The test rules every project enforces with tooling, whatever the language. The language's own standards choose the tools and write the configuration; this page says what must hold.

## In the Single Check Command

The project's one non-mutating check command (the one CI runs) fails when any of these fail:

| Gate | Requirement |
| --- | --- |
| Suite passes | Every unit, property, and integration test that runs without external services passes |
| Coverage floor | Line and branch coverage of shipped source at or above the floor: 90% by default; a project that is mostly UI or CLI orchestration may set a lower floor (not below 70%) with a written reason. The composition root and generated code are the only exclusions, each listed with a reason |
| Random order | Tests run in random order with a reported seed, so hidden order dependence fails |
| No focused or skipped tests | Committed `only`/`focus` markers fail lint; a skip names the condition (platform, missing tool) in code, never a blanket disable |
| Strict assertions | Unregistered markers, unknown options, and tests that pass unexpectedly (`xfail` that passes) fail the run |
| No leaks | Mocks, stubs, environment variables, timers, and globals are restored after each test by configuration, not by hand |

## Outside the Check Command

| Gate | Requirement |
| --- | --- |
| Diff coverage | Reported on every pull request for the changed lines; advisory unless the owner makes it required |
| Built artifact | End-to-end tests run against the built, installed package or binary before a release, not only against source |
| Slow suites | Integration with real services, end to end, performance, and UX suites each have their own command and CI job |
| Mutation | A full run on a schedule and an advisory run on changed lines; never a merge or release gate. A score below the floor opens a work item; the floor only rises |

## Never

- Lower a coverage floor, skip a test, or widen an exclusion to make a change pass. A deliberate floor change is its own labelled change with a reason.
- Count a test that asserts nothing, or only a mock's configured return value, toward coverage.
- Treat a crashed or incomplete coverage or mutation run as a pass.
