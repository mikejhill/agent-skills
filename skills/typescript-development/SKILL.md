---
name: typescript-development
description: >-
  TypeScript standards for snippets, scripts, and Node, browser, or library
  projects: pnpm, strict tsc, typed ESLint, Prettier, Vitest,
  dependency-cruiser, src layout, class-first design, and TSDoc. Use when
  writing, refactoring, or reviewing TypeScript, or setting up a TypeScript
  or Node.js project.
---

# TypeScript Development

Produce TypeScript in one of three modes. This file holds the rules that always apply; load the references only when the task needs them.

## Modes

| Mode | Use when | Output |
| --- | --- | --- |
| **OneOff** | Snippet, expression, quick inline answer | A few typed lines, no file |
| **Script** | Single reusable file inside a project | One `.ts` file in `scripts/`, run with `node` (type stripping) or `tsx`, checked by the project's config |
| **FullProject** | Package, library, service, CLI, browser app, or multi-file code | `src/` project managed by pnpm |

Default to **FullProject** when ambiguous. Pick the target too: Library, CLI or service (Node), or Browser. Details: [references/modes.md](references/modes.md).

**Existing repositories:** inspect `package.json`, the lockfile, runtime pin, tsconfigs, and lint and test config first. Keep a working package manager, linter, test runner, and module format; a narrow edit does not authorize a toolchain migration. Propose a migration separately with its impact.

## Core Rules (Script and FullProject)

**Toolchain**

- Node.js: current Active LTS, exact version in `.node-version`. `engines` states the supported range; CI installs from `.node-version`.
- pnpm for dependencies, locking, and running: exact `packageManager` field, committed `pnpm-lock.yaml`, `pnpm install --frozen-lockfile` to reproduce. Never npm or Yarn lockfiles in a new project, never global installs; tools are local devDependencies run through `pnpm exec` or scripts.
- TypeScript on the newest version typescript-eslint supports (6.0.x until its peer range includes 7); upgrade the compiler and typescript-eslint together.
- `tsc` with the strict compiler options in [project-setup.md](references/project-setup.md) for type checking and Node builds; Vite for browser bundles.
- ESLint flat config with typescript-eslint `strictTypeChecked` + `stylisticTypeChecked`, plus eslint-plugin-jsdoc and @vitest/eslint-plugin; `--max-warnings 0`. Prettier owns formatting.
- Vitest with v8 coverage for tests; dependency-cruiser for the architecture rules; tsx only to run TypeScript in development.
- package.json scripts are the task runner: `pnpm check` (never mutates) and `pnpm fix` must exist, and `pnpm check` must pass before delivery. `check` runs every gate: `tsc`, ESLint, `prettier --check`, `depcruise` with error-severity rules, `vitest run --coverage` with `coverage.thresholds` of at least 90 for lines, branches, functions, and statements in `vitest.config.ts`, and the target's build.
- Tool config lives in one conventional file per tool (`tsconfig.json`, `eslint.config.mjs`, `vitest.config.ts`, `.dependency-cruiser.mjs`); no legacy or duplicate configs.

**Layout**

- All FullProject source lives in `src/`; tests live in `tests/`, mirroring `src/` as `<module>.test.ts`.
- `src/index.ts` is the deliberate public API of a library; `src/main.ts` is the composition root and the only module with start-up side effects.
- Divide by feature, never by technical role: flat files for one feature, then `src/<feature>/` folders with an `index.ts` public surface, then `core/` and `adapters/` inside a feature that grows, following any architecture standards the user has, as in [project-setup.md](references/project-setup.md#package-structure). dependency-cruiser enforces the direction.

**Design**

- Classes for stateful services, use cases, adapters, and the application boundary; inject collaborators through the constructor and keep internals in `#private` fields. Readonly interfaces for values. Plain functions only for stateless parsers and transforms, where a static-only class is an error.
- No module-level mutable state or work at import time outside `src/main.ts`. Guard clauses first; at most 3 levels of nesting (enforced).
- Group by domain or feature. Domain logic never imports transport, file system, CLI, or framework code.

**Typing**

- Annotate every function return and exported signature (enforced); infer locals and contextual callbacks.
- No `any`, unchecked `as` casts, non-null `!`, `@ts-ignore`, or enums (compiler-enforced through `erasableSyntaxOnly`). Use string unions or `as const` objects.
- Receive JSON, environment, argv, and untyped libraries as `unknown`; decode into readonly domain types at the boundary. A type parameter or assertion is not validation.
- Discriminated unions with exhaustive `switch`; `import type` for types.

**Documentation and comments**

- Every file starts with a `/** @file ... */` comment stating what it is for (enforced).
- Every class, method, function, interface, and type alias has a TSDoc comment: one line by default; `@param`, `@returns`, `@throws` only when they say more than the types.
- Short comments as logical headers for blocks; inline comments only for surprising behaviour, workarounds, and deliberate rule exceptions.

**Errors and output**

- Expected failures extend one `AppError` class; preserve causes with `{ cause }`. Catch as `unknown`, narrow deliberately, never swallow.
- Program output to stdout through an injected writer; diagnostics to stderr. No `console` (enforced).

## Procedure

1. Pick the mode and target ([modes.md](references/modes.md)); for an existing repository, read its toolchain first.
2. **FullProject:** scaffold with the commands and configuration in [project-setup.md](references/project-setup.md).
3. **Script:** add `scripts/<name>.ts`, run it with `node scripts/<name>.ts`, and let the project's `check` cover it ([modes.md](references/modes.md#script)).
4. Write code following [code-standards.md](references/code-standards.md); copy file skeletons from [templates.md](references/templates.md).
5. Write tests following [testing.md](references/testing.md).
6. Verify: `pnpm fix`, then `pnpm check`. Fix every finding; never weaken a config to pass. For packages and CLIs, also run the built output and a packed install ([profiles.md](references/profiles.md#packaging-verification)).

## References

| Read | When |
| --- | --- |
| [references/modes.md](references/modes.md) | Choosing a mode or target; writing a OneOff or Script |
| [references/project-setup.md](references/project-setup.md) | Creating or reconfiguring a project: runtime, pnpm, layout, package structure, tsconfig, ESLint, Prettier, Vitest, dependency-cruiser, Stryker, scripts |
| [references/code-standards.md](references/code-standards.md) | Writing or reviewing code: design, typing, naming, errors, logging, TSDoc |
| [references/cli.md](references/cli.md) | Building a command-line interface or entry point |
| [references/testing.md](references/testing.md) | Writing or reviewing Vitest tests, fakes, coverage, mutation |
| [references/templates.md](references/templates.md) | Copy-paste skeletons for every FullProject file |
| [references/profiles.md](references/profiles.md) | Browser/Vite, workspace, CommonJS or dual packages, existing Biome setups, packaging verification |
| [references/examples.md](references/examples.md) | Boundary decoding, generics, and a refactor example |

## Scope

**In scope:** TypeScript scripts, CLIs, libraries, Node services, browser apps, refactors, packaging, testing.

**Owned elsewhere:** repository baseline (root files, `docs/` tree, CI, releases), quality-gate policy, language-agnostic architecture and package layout, documentation style, and test design and required test gates follow any standards the user has for those subjects. This skill supplies the TypeScript tools and mappings for them and stands alone when none exist.

User requirements override these defaults unless they break a core rule above; when they do, say so and ask.

## Trade-offs

When ambiguous, choose the left side:

- Maintainability over brevity
- Explicit contracts over inference at module boundaries
- Classes for state and orchestration over loose functions
- Tooling-enforced rules over instruction-only rules
- Failing loudly over guessing
