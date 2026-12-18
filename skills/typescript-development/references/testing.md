# Testing

Vitest standards for FullProject. Test design (one behaviour per test, naming, boundaries, test data, anti-patterns) follows any standards the user has for designing tests; this file covers how to apply them in TypeScript. Where none exist, the rules below stand alone.

## Layout

```text
tests/
├── fixtures/                    # Static data files (sample JSON, CSV, ...)
├── setup.ts                     # Per-test cleanup (real timers)
├── stats/
│   ├── core/
│   │   └── stats-service.test.ts    # Mirrors src/stats/core/stats-service.ts
│   └── adapters/
│       └── file-text-source.test.ts # Real technology: temp dirs, local servers
└── cli/
    ├── application.test.ts
    └── command-line.test.ts
```

Tests import source through relative `.js` paths (`../../../src/stats/core/stats-service.js`); `tsconfig.json` type-checks them, the build excludes them.

## Rules

- Test files `<module>.test.ts`; one top-level `describe` per unit, named after it (`"StatsService.measure"`), with `it` (enforced) stating the expected behaviour.
- Every public class and function has tests for:
    1. the success path,
    2. each documented error (`await expect(promise).rejects.toThrow(InputError)`, `expect(() => fn()).toThrow(UsageError)`),
    3. boundaries (empty input, zero, one, maximum, missing values).
- `it.each([...])` with object rows and `$field` names when the same logic runs over 3+ inputs.
- Arrange / Act / Assert, separated by blank lines.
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
- Builders for complex values take a `Partial<T>` of overrides over valid defaults.

## Beyond Unit Tests

| Suite | How |
| --- | --- |
| Type-level contracts | `expectTypeOf` in a test, or a described `@ts-expect-error` line that must keep failing |
| Property-based | fast-check `fc.assert(fc.property(...))` inside an `it` |
| Built artifact | After `pnpm build`, run `dist/main.js` with `execFile(process.execPath, ...)` and assert stdout, stderr, and exit code; for packages, install the packed tarball ([profiles.md](profiles.md#packaging-verification)) |
| Browser end to end | Playwright against the built app ([profiles.md](profiles.md#browser-and-vite)) |
| Mutation | StrykerJS on a schedule and as an advisory PR diff run, never in `pnpm check` ([project-setup.md](project-setup.md#strykerconfigjson)) |

Keep integration and end-to-end suites runnable on their own: a separate folder (`tests/e2e/`) with its own script and, when needed, a Vitest project.

Complete test files: [templates.md](templates.md).
