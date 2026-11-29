# Test Suites

Pick the suites a project needs by risk. Keep each in its own folder or marker so it can run alone.

| Suite | Proves | Rules |
| --- | --- | --- |
| Unit | One unit's behavior with fakes at its ports | Fast, any OS, no I/O. Most tests live here |
| Property | Invariants over generated inputs | Fixed seed in CI; keep each failing example as a regression test |
| Integration | One real boundary: file system, OS API, database, network service | Real dependency or an official local emulator; clean up everything |
| End to end | The shipped entry point (CLI, app, service) in a separate process | Drive it as a user would; assert on output, exit codes, and side effects |
| Contract | A boundary matches its schema or the other side's expectations | Validate against the published schema or recorded consumer contract |
| Performance | Budgets for hot paths and whole operations | Named budgets with headroom; run without coverage tracing; fail on regression, not on noise |
| UX | Each promised user-facing behavior, by ID | One or more tests per promise; drive real widgets or terminal output; capture screenshots in each theme |
| Mutation | The suite notices small code changes | Scheduled full run, optional advisory run on changed lines, never a gate; track the score against a floor that only rises; fix survivors retroactively |

- Map each user-facing promise to the test that proves it, in a table in the project's docs. A promise without a test is not a promise.
- Document every suite with its folder, where it runs, and the command that runs it. One command runs everything except slow budgets and mutation.
- Coverage counts unit, property, integration, end-to-end, and UX tests together. Report diff coverage on PRs.
- Platform-specific suites run on that platform in CI. A portable core runs on every supported OS.
