# Intent

Make agents write tests that prove one behavior each, fail with a message that pinpoints the defect, and together cover the code without redundancy or false confidence. Renamed from `testing-standards`.

## Goals

1. Tests are correct on first run: field names, signatures, and constructor arguments match the production code.
2. Every test can fail and, when it does, explains the defect without opening the test source.
3. The suite covers success, error, and boundary paths by risk, without duplicate tests.
4. False-confidence tests (no-ops, tautologies, mirrors, flaky tests) are caught and removed.

## Requirements

- Language-agnostic: test design, naming, assertions, isolation, coverage strategy, failure diagnostics, and anti-pattern elimination for unit, integration, end-to-end, and acceptance tests.
- Out of scope: language-specific framework configuration, test runner setup, and CI pipeline design.
- Inspect production code signatures before writing test data. Never invent field names.
- Coverage targets: 90%+ lines for core library code, 70%+ for CLI or UI orchestration code. Coverage percentage alone is not a pass condition.
- Builders or factories for complex test data. Regression tests for every fixed bug.
- Module stubbing for code that depends on frameworks unavailable in the test environment.

## Log

- 2026-11-10: Imported into the SkillSinc library layout as `testing-standards`. Requirements above are taken from that skill.
- 2026-11-22: [agent] Renamed to `test-design` during the migration to the `skill-development` standard ("testing" is a gerund). Rewrote `SKILL.md` from 414 to about 100 lines: dropped the persona, the MUST/MUST NOT lists, and the validation section that repeated the rules. The anti-pattern catalog, coverage workflow, framework stubbing, and examples moved to `references/`.
- 2026-11-22: [agent] Removed named references to other skills and instruction files; adjacent concerns are now described by capability ("any ... standards the user has") so the skill stands alone.
- 2026-11-28: [operator] "Verification patterns: Various test suites, SAST, high deterministic quality standards, performance, UX, mutation." Added `references/suites.md`: a language-agnostic catalog of suites (unit, property, integration, end to end, contract, performance, UX, mutation), with UX promises mapped to tests and mutation kept off the PR path.
- 2026-11-29: [operator] "Mutation tests are extremely slow, so they should not be included as blockers for any activities. However, they are also highly valuable." The mutation row now allows an advisory run on changed lines and says the floor only rises.
- 2026-12-18: [operator] "Can testing standards be applied centrally as well, both for strict requirements and for guiding principles?" Added references/required-gates.md: what a project's test tooling must enforce in its single check command (coverage floor, random order, no focused tests, strict markers, restored mocks) and outside it (diff coverage, built-artifact tests, slow suites, mutation). Language skills configure the tools.
- 2026-12-18: [agent] Description now names test-gate policy: Claude did not load the skill for "which test rules should tooling enforce" (eval required-gates-trigger 0/3).
- 2026-12-21: [operator] "Essentially, all skills within the repository should be reviewed and refined." A rule to keep a test that exposes a bug, instead of bending its expected value, was tried and dropped: both harnesses already did that without the skill in 3 of 3 eval runs. A message on every assertion is no longer required, because it contradicted the language standards' own examples; the goal (a failure that is clear without opening the test) stays. Coverage targets now point to the enforced floor. Tables compacted and example numbering fixed.
- 2027-01-02: [agent] A test must also pass when the suite runs twice in one process. Three tests in one project did not, and random order cannot find this, because each run starts a new process. Eval case `second-run-outcome` added.
