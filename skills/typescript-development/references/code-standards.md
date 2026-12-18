# Code Standards

Rules for writing and reviewing Script and FullProject code. Anything `tsc`, ESLint, or dependency-cruiser enforces is noted as such; the rest is instruction-only and must be checked by inspection.

## File Header

Every `.ts` file starts with a file comment stating what the file is for (ESLint `jsdoc/require-file-overview`):

```typescript
/** @file Scan a directory tree and report enabled configuration files. */
```

- One sentence, two at most. Say what the file is responsible for, not how it works.
- Required on tests, scripts, and configuration files too. In an executable entry, the shebang comes first.

## Design

Prefer classes for anything with state, collaborators, or a lifecycle. A module holds one cohesive responsibility, not a bag of functions.

### Rules

- Services, use cases, adapters, and the application boundary are classes that take collaborators in the constructor and keep them in `readonly #field`s.
- Values are readonly interfaces or types (`readonly` properties and arrays): compile-time shallow protection, not deep immutability. Validate before constructing one; holding a value means it is valid.
- Plain exported functions are right for stateless parsing, decoding, and transforms. A class with only static members is an error (`no-extraneous-class`); don't wrap functions in one.
- Private helpers are `#private` methods or `static #helpers` on the class that uses them, or module-private functions next to their caller. No `utils.ts`.
- Interfaces for ports and structural contracts; abstract classes only for a real shared invariant or implementation. Don't create an interface per class by reflex.
- Prefer composition; inherit only for genuine *is-a* relationships, at most 2 levels deep.
- One responsibility per class. Split one that passes ~200 lines or mixes I/O with decisions.
- Constructors validate and store; they don't do I/O. Use a `static async create(...)` factory when construction needs I/O.
- Module level holds only imports, constants, types, classes, and functions. No mutable module state, singletons, or work at import time; only `src/main.ts` starts anything.
- Guard clauses and early returns; at most 3 levels of nesting (ESLint `max-depth`) and complexity 10 (`complexity`).

### Dependency direction

- Code is divided by feature; a feature's internals are private to it, and other code imports only its `index.ts` (dependency-cruiser).
- Domain values and use cases depend on ports they own, never on concrete HTTP, database, file-system, or CLI code. Adapters translate external data and errors. Only the composition root wires concrete classes (dependency-cruiser).
- No circular imports (dependency-cruiser). A folder's `index.ts`, when it has one, is an intentional public surface, not a barrel that drags adapters into the core.

## Naming

Enforced by ESLint `naming-convention` except file names:

| Element | Convention | Example |
| --- | --- | --- |
| Files, folders, package names | kebab-case; folders named for features, not roles | `stats-service.ts`, `stats/` |
| Classes, interfaces, type aliases | PascalCase, no `I` prefix | `StatsService`, `TextSource` |
| Functions, methods, properties, variables | camelCase | `parseCommandLine`, `retryCount` |
| Module constants | UPPER_SNAKE_CASE or camelCase | `USAGE`, `defaultTimeoutMs` |
| `as const` lookup objects | PascalCase, paired with a same-named type | `ExitCode` |
| Private members | `#name` | `#source` |
| Tests | `<module>.test.ts` in the mirrored `tests/` path | `tests/stats/core/stats-service.test.ts` |

Names describe intent; booleans read as predicates (`isExpired`, `hasErrors`). Units go in the name when a type can't carry them (`timeoutMs`). Honor framework conventions where a framework requires them (PascalCase components, route file names, default exports in config files).

## Typing

Strict `tsc` plus typed ESLint is the gate.

**Required:**

- Return types on every function and method; explicit types on exported signatures (ESLint). Infer locals, literals, and contextual callback parameters.
- `readonly` on value properties and array parameters; accept `readonly T[]` / `ReadonlyMap`, return concrete types.
- Discriminated unions for states and results, handled with an exhaustive `switch` (`switch-exhaustiveness-check`).
- String unions or `as const` objects instead of enums (compiler-enforced by `erasableSyntaxOnly`).
- `import type` / `export type` for types (`consistent-type-imports`, `verbatimModuleSyntax`).
- `satisfies` to check a literal against a type without widening it.
- Generics only to relate input and output types, with constraints.
- Parse, don't validate: receive JSON, environment variables, argv, storage, and untyped libraries as `unknown`, then decode once into domain types, checking shape and semantic bounds. A small decoder suits simple data; a schema library (Zod or Valibot, or the one the project has) suits nested or reused schemas.

**Forbidden:**

- `any`, explicit or leaking (`no-explicit-any`, `no-unsafe-*`), except inside a typed adapter around an untyped library, with a comment and tests.
- `as T` on untrusted data, non-null `!`, and double assertions (`as unknown as T`).
- `@ts-ignore` and `@ts-nocheck`. `@ts-expect-error` only with a description, for a known diagnostic or a negative type test.
- A generic `fetch<T>()` that returns unchecked data as `T`.

## Errors

- One `AppError` base class (it sets `name` from the subclass) and a few specific subclasses callers need to tell apart (`InputError`, `UsageError`); a typed result union where failure is an expected outcome the caller must branch on.
- Built-in errors (`TypeError`, `RangeError`) are fine for programming errors.
- Messages carry context: what failed, what was expected, what was found.
- Preserve causes: `new InputError(message, { cause: error })`.
- Catch as `unknown` and narrow (`useUnknownInCatchVariables` via `strict`). Catch close to the cause and only what you handle; never swallow. Log once, where the error is handled, not at each rethrow.
- Await or return every promise (`no-floating-promises`, `no-misused-promises`); release resources in `finally`.

## Logging and Output

- No `console` (ESLint `no-console`). Results go to stdout and diagnostics to stderr through injected writers (`{ write(text: string): unknown }`), so tests capture both.
- Services take an injected structured logger (pino or the project's logger) writing to stderr, configured once in `src/main.ts`; libraries never configure logging.
- Never log secrets, tokens, or full personal data.

## TSDoc and Comments

Presence is enforced by ESLint `jsdoc/require-jsdoc` on classes, methods (constructors excepted), functions, interfaces, interface methods, and type aliases. Content is instruction-only:

- One line by default, imperative for methods and functions (`Return the parsed settings.`), a noun phrase for types (`Settings for one run.`).
- Add `@param`, `@returns`, or `@throws` only when they add information beyond the types: units, invariants, side effects, or the domain error thrown. Never repeat types in TSDoc (`jsdoc/no-types`).
- Short comments as logical headers for blocks (`// Load and filter`); if a header needs a sentence, the block wants its own method.
- Inline comments only for surprising behaviour, workarounds with a link, or a deliberate rule exception (`// eslint-disable-next-line <rule> -- <reason>`).
- No commented-out code. `TODO` comments carry an owner or issue link.

## General Practices

- Prefer the platform: `node:` built-ins (`fs/promises`, `path`, `url`, `util.parseArgs`), `fetch`, `AbortSignal.timeout`, `structuredClone`.
- Resolve paths with `node:path` and package-relative files from `import.meta.url`; no hard-coded user directories, URLs, or credentials.
- Read configuration at the edge (arguments, environment, files), decode it once, and inject it as a readonly settings object.
- `async` only for real I/O; don't mix callback and promise APIs in one class.
- Extract a private method when logic repeats, nesting passes 2 levels, a method passes ~20 lines, or a step deserves a name.

Sources: [typed linting](https://typescript-eslint.io/getting-started/typed-linting/), [shared configs](https://typescript-eslint.io/users/configs/), [ESLint flat config](https://eslint.org/docs/latest/use/configure/configuration-files), [TypeScript compiler options](https://www.typescriptlang.org/tsconfig/).
