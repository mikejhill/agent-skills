# Testing

Vitest standards for FullProject. Test design (one behaviour per test, naming, boundaries, test data, anti-patterns) follows any standards the user has for designing tests; this file covers how to apply them in TypeScript. Where none exist, the rules below stand alone.

## Layout

```text
tests/
├── fixtures/                    # Static data files (sample JSON, CSV, ...)
├── setup.ts                     # Per-test cleanup (real timers)
├── support/                     # Fakes, builders, and harness classes shared by files
├── stats/
│   ├── core/
│   │   └── stats-service.test.ts    # Mirrors src/stats/core/stats-service.ts
│   └── adapters/
│       └── file-text-source.test.ts # Real technology: temp dirs, local servers
├── cli/
│   ├── application.test.ts
│   └── command-line.test.ts
├── integration/                 # Needs containers or services
├── e2e/                         # The built artifact in its own process
└── performance/                 # Budgets, *.bench.ts
```

Tests import source through relative `.ts` paths (`../../../src/stats/core/stats-service.ts`); `tsconfig.json` type-checks them, the build excludes them.

## Rules

- Test files `<module>.test.ts`; one top-level `describe` per unit, named after it (`"StatsService.measure"`), with `it` (enforced) stating the expected behaviour.
- Test helpers are classes too: fakes, builders, and a harness that builds the unit with its fakes (`new ApplicationHarness(...)`). ESLint rejects top-level functions in tests as well.
- Every public class and method has tests for:
    1. the success path,
    2. each documented error (`await expect(promise).rejects.toThrow(InputError)`, `expect(() => CommandLine.parse(argv)).toThrow(UsageError)`),
    3. boundaries (empty input, zero, one, maximum, missing values).
- `it.each([...])` with object rows and `$field` names when the same logic runs over 3+ inputs.
- Arrange / Act / Assert, separated by blank lines; no `if` in a test (enforced). Compare objects with `toStrictEqual` (enforced).
- Give `expect` a message naming what is checked: `expect(code, "exit code").toBe(ExitCode.usage)`.
- Await every async assertion; a missing `await` passes silently (`vitest/valid-expect`).
- Test through public APIs; never reach into `#private` members.
- Fake ports with small in-memory classes implementing the port interface, injected through the constructor. Use `vi.fn()` or `vi.spyOn` only for process boundaries without a port; `restoreMocks`, `unstubEnvs`, and `unstubGlobals` reset them after each test, and `tests/setup.ts` restores real timers.
- Deterministic: no real network, no sleeps, no wall-clock or order dependence. Inject a clock or use `vi.useFakeTimers()`; tests run shuffled.
- File-system tests use `mkdtemp(join(tmpdir(), ...))` and remove the directory in `afterEach`.
- No `.only` or `.skip` in committed code (enforced).
- Coverage ≥ 90% for lines, branches, functions, and statements (`pnpm test`); a drop below fails the run. `src/main.ts` is the only exclusion.

## Fakes and Builders

```typescript
/** In-memory TextSource fake keyed by input name. */
class FakeTextSource implements TextSource {
  readonly #texts: ReadonlyMap<string, string>;

  constructor(texts: Record<string, string>) {
    this.#texts = new Map(Object.entries(texts));
  }

  /** Return the stored text or fail like the real adapter. */
  read(name: string): Promise<string> {
    const text = this.#texts.get(name);
    return text === undefined
      ? Promise.reject(new InputError(`Cannot read ${name}`))
      : Promise.resolve(text);
  }
}
```

- A fake used by one file stays in that file; shared fakes and builders live in `tests/support/<name>.ts`.
- A fake honours the port's contract, errors included.
- A builder class for complex values takes a `Partial<T>` of overrides over valid defaults.

## Suites

Pick suites by risk, following any standards the user has for designing tests. The tool for each is fixed:

| Suite | Tool | Where and how | Command |
| --- | --- | --- | --- |
| Unit, with coverage | Vitest, `@vitest/coverage-v8` | Mirrored `tests/`, fakes at the ports | `pnpm test`, in `check` |
| Adapter against local technology | Vitest | Mirrored `tests/`; temporary directories and in-process servers, so it runs in `pnpm test` | `pnpm test`, in `check` |
| Property-based | fast-check 5 | `await fc.assert(fc.property(...))` inside an `it`; keep a failing example as a regression test | `pnpm test`, in `check` |
| Type-level contracts | Vitest `expectTypeOf`, or a described `@ts-expect-error` | Next to the unit's tests; `tsc` checks them | `pnpm typecheck`, in `check` |
| Integration with services | Vitest and Testcontainers | `tests/integration/`, its own Vitest project | `pnpm test:integration` |
| HTTP dependencies | MSW, at the adapter only | The adapter's test file | `pnpm test`, in `check` |
| End to end: CLI, service | Vitest with `node:child_process` | `tests/e2e/`; runs `dist/` in its own process | `pnpm test:e2e`, in `verify` |
| End to end: browser | Playwright | `tests/e2e/*.spec.ts` against the built app | `pnpm test:e2e`, in `verify` |
| UX and accessibility | Playwright and `@axe-core/playwright` | The same folder; each promised behavior, WCAG 2.2 AA, both themes, keyboard use | `pnpm test:e2e`, in `verify` |
| Performance: code | Vitest `bench` | `tests/performance/*.bench.ts` with an asserted p99 budget | `pnpm test:performance` |
| Performance: HTTP | autocannon | `scripts/load-test.ts` with latency, throughput, and error budgets | `pnpm test:load` |
| Published package | publint, attw, packed install | [profiles.md](profiles.md#packaging-verification) | `pnpm package:check`, in `verify` |
| Mutation | StrykerJS | Scheduled full run, advisory on a pull request's changes; never a merge gate | `pnpm test:mutation` |

- Add a tool only when its suite applies. Do not add Jest, Mocha, Cypress, Sinon, or nyc beside these.
- Performance budgets leave headroom for slower CI machines and run without coverage.
- Mutation survivors become tests; reports land in `reports/mutation/`.

Complete test files: [templates.md](templates.md), [service.md](service.md), and [browser.md](browser.md).
