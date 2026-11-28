# Characterization tests

Characterization tests record what code does today so a rewrite can prove it still does the same. They are not a judgment of what the code should do.

## Choosing a technique

| Situation | Technique |
| --- | --- |
| Pure functions, small units | Table-driven tests over representative, boundary, and error inputs, with the observed outputs as expected values. |
| Large or structured output (reports, rendered files, CLI output) | Golden files: capture output once from the unmodified code, commit it, compare byte for byte or after normalizing volatile fields. |
| A CLI or service as a whole | Run the real entry point as a subprocess or over its real interface; assert exit code, stdout, stderr, and files written. |
| Code with external calls | Record the interaction at the boundary (request and response fixtures, a fake server) instead of mocking internals that are about to move. |
| Combinatorial inputs | Generate the input grid, capture all outputs into one approved file, and diff it after the change. |

## Rules

- Test through the interface that will survive the rewrite. A test that imports a private function you are about to delete pins nothing.
- Normalize only what is truly volatile: timestamps, temp paths, random IDs, ordering that is documented as unordered. Normalizing anything else hides a behavior change.
- Make captured tests deterministic: fixed seeds, fixed clock, isolated temp directories, no network unless the test is about the network.
- Keep secrets and personal data out of fixtures. Prefer synthetic inputs and test accounts. Strip authorization headers, cookies, tokens, and personal fields from recordings, and read every captured file before staging it.
- Commit golden files alongside the tests. Regenerating them is a behavior change and needs the same scrutiny as editing an expected value.
- Coverage is a map, not proof. A line counted as covered can still have unasserted behavior. For each changed module, check that its observable results are asserted, not only executed.

## Coverage tooling

- Use the project's existing coverage tool and configuration. If none exists and the run's scope allows tooling changes, add the ecosystem's standard tool and wire it into the documented test command.
- Report line and branch coverage together; branch coverage reveals untested error paths.
- When coverage cannot run (unsupported runtime, generated code), state it and fall back to a manual inventory of public entry points and the tests that exercise each.
