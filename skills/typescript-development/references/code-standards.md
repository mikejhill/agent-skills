# Code Standards

Rules for writing and reviewing Script and FullProject code. Anything `tsc`, ESLint, or dependency-cruiser enforces is noted as such; the rest is instruction-only and must be checked by inspection.

## File Header

Every `.ts` file starts with a file comment stating what the file is for (ESLint `jsdoc/require-file-overview`):

```typescript
/** @file Scan a directory tree and report enabled configuration files. */
```

- One sentence, two at most. Say what the file is responsible for, not how it works.
- Required on tests, scripts, and configuration files too. In an executable entry, the shebang comes first.

## Class-First Design

Prefer classes strongly. A module is a home for one or a few cohesive classes, not a bag of functions.

### Rules

- Put behavior in methods. ESLint rejects top-level functions, constants that hold a function, module-level `let`, and statements outside entry files. If you are about to write a function, find or create the class it belongs to.
- Accepted exceptions only:
  - callbacks passed inline (`map`, event handlers, `describe` and `it`),
  - components and hooks a UI framework requires ([browser.md](browser.md#framework-components)),
  - a function export a third-party API requires, with a described `eslint-disable-next-line`.
- Stateless behavior is a `static` method on the class that owns the concept (`CommandLine.parse`, `Note.create`). Name a static-only class for that concept, never `Utils` or `Helpers`. Once it needs a collaborator or a setting, make it an instance.
- Entry point: `src/main.ts` declares a `Main` class whose `static run` builds the object graph, and ends with the one statement that calls it.
- Data:
  - A plain record is an interface with `readonly` members.
  - A value with rules is a class with `readonly` fields, a private constructor, and a static factory that validates, so holding an instance means it is valid.
  - A bounded set of values is a string union, or an `as const` object when code needs the values at run time. Never magic strings.
- Services, use cases, adapters, and views are classes that take collaborators in the constructor and keep them in `readonly #field`s. With three or more, take one `<Class>Dependencies` object.
- Encapsulation: `#private` for fields and methods, a getter for state callers may read, and a small deliberate public surface. The `private` keyword is only for constructors. `protected` only in a class designed for inheritance.
- Interfaces are for ports and structural contracts; `implements` them explicitly. Abstract classes only share a real implementation. Don't create an interface per class by reflex.
- Prefer composition; inherit only for genuine *is-a* relationships, at most 2 levels deep. Mark overrides `override` (compiler-enforced).
- One responsibility per class. Split one that passes ~200 lines or mixes I/O with decisions.
- Constructors validate and store; they do no I/O. Use a `static async create(...)` factory when construction needs I/O.
- Pass a method as a callback through an arrow (`(item) => this.#convert(item)`); a detached method loses `this` (ESLint `unbound-method`).
- No decorators or constructor parameter properties: they do not run under Node type stripping.

### Shape of a service class

```typescript
/** Collaborators of InvoiceSender. */
export interface InvoiceSenderDependencies {
  readonly invoices: InvoiceRepository;
  readonly mailer: Mailer;
  readonly logger: Logger;
}

/** Sends every unsent invoice once. */
export class InvoiceSender {
  static readonly #batchSize = 50;

  readonly #deps: InvoiceSenderDependencies;

  constructor(deps: InvoiceSenderDependencies) {
    this.#deps = deps;
  }

  /** Send the next batch and return how many were sent. */
  async sendBatch(): Promise<number> {
    const invoices = await this.#deps.invoices.unsent(InvoiceSender.#batchSize);
    for (const invoice of invoices) {
      await this.#send(invoice);
    }
    this.#deps.logger.info({ count: invoices.length }, "Invoices sent");
    return invoices.length;
  }

  /** Deliver one invoice, then record it so a rerun skips it. */
  async #send(invoice: Invoice): Promise<void> {
    await this.#deps.mailer.deliver(invoice.recipient, invoice.render());
    await this.#deps.invoices.markSent(invoice.id);
  }
}
```

Order members: static fields, instance fields, constructor, static factories, public methods, private methods.

### Dependency direction

- Code is divided by feature; a feature's internals are private to it, and other code imports only its `index.ts` (dependency-cruiser).
- Domain values and use cases depend on ports they own, never on concrete HTTP, database, file-system, or CLI code. Adapters translate external data and errors. Only the composition root wires concrete classes (dependency-cruiser).
- No circular imports (dependency-cruiser). A folder's `index.ts`, when it has one, is an intentional public surface, not a barrel that drags adapters into the core.

## Imports

- Order: Node built-ins, packages, then the project's own modules; a blank line between groups, alphabetical within one (ESLint `import-x/order` fixes it).
- Relative paths with the `.ts` extension. No `paths` aliases: they change type resolution only, not what runs.
- Named exports only; default exports just where a tool loads the file (configuration) or a framework requires it.
- `import type` for types. Import a symbol from the feature's `index.ts`, or from its defining module inside the same feature.
- `node:` prefix for built-ins, and `import process from "node:process"` rather than the global.
- `index.ts` files list names explicitly, never `export *`.
- Dynamic `import()` only to defer something expensive or optional.

## Naming

Enforced by ESLint `naming-convention` and `unicorn/filename-case`:

| Element | Convention | Example |
| --- | --- | --- |
| Files, folders, package names | kebab-case; folders named for features, not roles | `stats-service.ts`, `stats/` |
| Classes, interfaces, type aliases | PascalCase, no `I` prefix | `StatsService`, `TextSource` |
| Methods, properties, variables | camelCase | `sendBatch`, `retryCount` |
| Constants | `static readonly` camelCase on the owning class; UPPER_SNAKE_CASE at module level when several classes share one | `#maxLength`, `DEFAULT_TIMEOUT_MS` |
| `as const` lookup objects | PascalCase, paired with a same-named type | `ExitCode` |
| Private members | `#name` | `#source` |
| Tests | `<module>.test.ts` in the mirrored `tests/` path | `tests/stats/core/stats-service.test.ts` |

Names describe intent; booleans read as predicates (`isExpired`, `hasErrors`). Units go in the name when a type can't carry them (`timeoutMs`). Honor framework conventions where a framework requires them (PascalCase components, route file names, default exports in config files).

## Typing

Strict `tsc` plus typed ESLint is the gate.

**Required:**

- Return types on every method and explicit types on exported signatures (ESLint). Infer locals, literals, and contextual callback parameters.
- `readonly` on value properties and array parameters; accept `readonly T[]` / `ReadonlyMap`, return concrete types.
- Discriminated unions for states and results, handled with an exhaustive `switch` (`switch-exhaustiveness-check`).
- String unions or `as const` objects instead of enums (compiler-enforced by `erasableSyntaxOnly`).
- `import type` / `export type` for types (`consistent-type-imports`, `verbatimModuleSyntax`).
- `satisfies` to check a literal against a type without widening it.
- Generics only to relate input and output types, with constraints.
- Parse, don't validate: receive JSON, environment variables, argv, storage, and untyped libraries as `unknown`, then decode once into domain types, checking shape and semantic bounds. One or two fields can be narrowed by hand; use Zod (or the schema library the project has) for anything nested, with the schema as a `static readonly #schema` on the decoding class ([example](examples.md#decode-external-data-in-an-adapter)).
- Explicit comparisons for nullable or non-boolean conditions: `count > 0`, `name !== undefined` (`strict-boolean-expressions`).

**Forbidden:**

- `any`, explicit or leaking (`no-explicit-any`, `no-unsafe-*`), except inside a typed adapter around an untyped library, with a comment and tests.
- Narrowing with `as T` (`no-unsafe-type-assertion`), non-null `!`, and double assertions (`as unknown as T`).
- `@ts-ignore` and `@ts-nocheck`. `@ts-expect-error` only with a description, for a known diagnostic or a negative type test.
- A generic `fetch<T>()` that returns unchecked data as `T`.

## Errors

- One `AppError` base class (it sets `name` from the subclass) in `src/shared/errors.ts`, and a few specific subclasses callers need to tell apart (`InputError`, `UsageError`); a typed result union where failure is an expected outcome the caller must branch on.
- Built-in errors (`TypeError`, `RangeError`) are fine for programming errors.
- Messages carry context: what failed, what was expected, what was found.
- Preserve causes: `new InputError(message, { cause: error })` (ESLint `preserve-caught-error`).
- Catch as `unknown` and narrow (`useUnknownInCatchVariables` via `strict`). Catch close to the cause and only what you handle; never swallow. Log once, where the error is handled, not at each rethrow.
- Rethrow what you do not handle. Only the delivery shell turns errors into exit codes, responses, or messages; an unexpected error reaches Node's default handler with its stack trace. Do not install `uncaughtException` handlers that keep the process running.
- Await every promise (`no-floating-promises`, `no-misused-promises`), with `return await` inside `try`. Run independent work with `Promise.all`; use `Promise.allSettled` when one failure must not hide the others.
- Release resources in `finally`, or with `await using` where the API supports it. Give network calls and child processes a timeout.
- Retry only idempotent operations, only on errors known to be transient, with a limit and backoff.

## Logging and Output

- No `console` (ESLint `no-console`). Results go to stdout and diagnostics to stderr through injected writers (`{ write(text: string): unknown }`), so tests capture both.
- Classes that log take the `Logger` port from [service.md](service.md#srcsharedloggerts). `src/main.ts` configures pino once, writing to stderr, and gives each part a child logger (`logger.child({ component: "http" })`). Libraries accept the port and never configure or depend on a logger.
- Structured first: `logger.info({ orderId, count }, "Order shipped")`. The message is a constant sentence; values go in the context object, never interpolated.
- Levels: `debug` diagnostics, `info` milestones, `warn` recovered problems, `error` failures that need attention, with the error as `err` so pino records its stack.
- Carry a request or job ID in the child logger's context.
- Never log secrets, tokens, or full personal data; set pino `redact` paths for fields that could hold them.

## TSDoc and Comments

Presence is enforced by ESLint `jsdoc/require-jsdoc` on classes, methods (constructors excepted), interfaces, interface methods, and type aliases, and `jsdoc/informative-docs` rejects a comment that only repeats the name. The rest is instruction-only:

- One line by default: imperative for methods (`Return the parsed settings.`), a noun phrase for types (`Settings for one run.`), and what it does for a service class (`Sends every unsent invoice once.`).
- Libraries document every exported symbol for its callers, with an `@example` where use is not obvious.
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
