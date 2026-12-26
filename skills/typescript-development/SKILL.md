---
name: typescript-development
description: >-
  TypeScript standards for snippets, scripts, CLIs, libraries, services, and
  browser apps: class-first design, pnpm, strict tsc, typed ESLint, Prettier,
  Vitest, dependency-cruiser, and src layout. Use when writing,
  refactoring, or reviewing TypeScript, or setting up a TypeScript or Node.js
  project.
---

# TypeScript Development

Produce TypeScript in one of three modes. This file holds the rules that always apply; load the references only when the task needs them.

## Modes

| Mode | Use when | Output |
| --- | --- | --- |
| **OneOff** | Snippet, expression, quick inline answer | A few typed lines, no file |
| **Script** | One reusable file for development or maintenance | One `.ts` file in a project's `scripts/`, run with `node` |
| **FullProject** | Anything shipped, long-lived, or with more than one file | `src/` project managed by pnpm |

Default to **FullProject** when ambiguous, and pick its target: library, CLI, service, worker, browser app, or single-file bundle. Details: [references/modes.md](references/modes.md).

**Existing repositories:** read `package.json`, the lockfile, runtime pin, tsconfigs, and lint and test configuration first. Keep a working package manager, linter, test runner, and module format, and match the surrounding code's structure, functions included; a narrow edit does not authorize a toolchain migration or a refactor to classes. The rules below then apply only where they fit what is there. Propose a migration separately with its impact.

## Core Rules (Script and FullProject)

**Design**

- Prefer classes strongly. Put behavior in methods; stateless behavior is a `static` method on the class that owns it.
- No top-level functions, function-valued constants, or module-level `let` (enforced). The only exceptions are callbacks passed inline, components and hooks a UI framework requires, and exports a third-party API requires as functions.
- Modules only declare: imports, plain-data constants, types, and classes. The entry file (`src/main.ts` or a script) ends with one statement that starts its class, such as `process.exitCode = await Main.run(process.argv.slice(2));` (enforced).
- Inject collaborators through the constructor; keep internals in `#private` members. Plain records are readonly interfaces; a value with rules is a class with a private constructor and a static factory that validates.
- No constructor parameter properties (`constructor(readonly line: number)`) or decorators: Node cannot run them. Declare the field and assign it.
- Guard clauses first; at most 3 levels of nesting, complexity 10, and 4 parameters (enforced).

**Toolchain**

- Node.js: current Active LTS, exact version in `.node-version`; `engines` states the supported range.
- pnpm with an exact `packageManager`, exact devDependency versions, a committed `pnpm-lock.yaml`, and `pnpm install --frozen-lockfile` in CI. No npm or Yarn lockfiles in a new project, and no global installs.
- TypeScript on the newest version typescript-eslint supports (6.0.x until its peer range includes 7); upgrade both together.
- `tsc` with every strict option in [tsconfig.json](assets/common/tsconfig.json) checks types and builds Node targets; Vite builds browser apps and single-file bundles. Node runs the source directly in development; no tsx or ts-node.
- ESLint flat config with typescript-eslint `strictTypeChecked` and `stylisticTypeChecked`, plus the import-x, unicorn, jsdoc, eslint-comments, and vitest plugins. It covers source, tests, scripts, and configuration files with `--max-warnings 0`. Prettier owns formatting.
- Vitest with v8 coverage, dependency-cruiser for architecture rules, knip for unused files, exports, and dependencies. Every other suite has a named tool in [testing.md](references/testing.md#suites).
- package.json scripts are the task runner. `pnpm check` never changes source files and runs every gate: `prettier --check`, ESLint, `tsc`, `depcruise` with error-severity rules, `knip`, `vitest run --coverage` with `coverage.thresholds` of at least 90 for lines, branches, functions, and statements, and the build. `pnpm fix` applies lint fixes, then formatting. `pnpm verify` adds end-to-end and package checks.

**Layout**

- All FullProject source lives in `src/`; tests live in `tests/`, mirroring `src/` as `<module>.test.ts`.
- Divide by feature, never by technical role: flat files for one feature, then `src/<feature>/` folders with an `index.ts` public surface, then `core/` and `adapters/` inside a feature that grows, following any architecture standards the user has, as in [project-setup.md](references/project-setup.md#package-structure). dependency-cruiser enforces the direction.
- Imports are named, sorted, and relative with the `.ts` extension (`./models.ts`), and use `node:` for built-ins. No default exports, path aliases, or barrels beyond a feature's `index.ts`.

**Typing**

- Annotate every function return and exported signature; infer locals.
- No `any`, unchecked `as` casts, non-null `!`, `@ts-ignore`, or enums. Use string unions or `as const` objects.
- Receive JSON, environment, argv, and untyped libraries as `unknown`; decode into readonly domain types at the boundary, with Zod for anything nested. A type parameter or assertion is not validation.
- Discriminated unions with an exhaustive `switch`.

**Documentation and comments**

- Every file starts with a `/** @file ... */` comment stating what it is for (enforced).
- Every class, method, interface, and type alias has a TSDoc comment: one line by default; `@param`, `@returns`, and `@throws` only when they say more than the types.
- Short comments as logical headers for blocks; inline comments only for surprising behavior, workarounds, and deliberate rule exceptions.

**Errors and output**

- Expected failures extend one `AppError` class. Preserve causes with `{ cause: error }`, catch as `unknown`, narrow deliberately, never swallow.
- Program output goes to stdout through an injected writer. Diagnostics go to stderr, through an injected `Logger` port that pino fills in services. No `console` (enforced).

## Procedure

1. Pick the mode and target ([modes.md](references/modes.md)); for an existing repository, read its toolchain first.
2. **New FullProject:** run the bundled script; there is no need to read it or the files it copies. `<skill-dir>` is the folder that holds this file.

   ```bash
   python3 "<skill-dir>/scripts/new_project.py" <cli|library|cli-library|service|browser|scripts> <folder> --name <package>   # Windows: py -3
   ```

   - It writes every configuration file and a sample feature, trimmed to the target, and never changes an existing file. `--config-only` leaves out the sample, for source that has no toolchain yet. In a project with a working toolchain, run it only if the user asked to replace that.
   - It prints JSON: `written`, `kept` (existing files it left alone), and, when `package.json` was kept, `package_json` with the values to merge into it. Ask before changing `type`, `exports`, `files`, or an existing script or version in a package that has users.
   - Then write the current Node LTS version to `.node-version`, replace the sample feature, and run `pnpm install`.
   - Without a shell or Python, write the files from `assets/` as [project-setup.md](references/project-setup.md#without-the-script) lists.
3. **Script:** add `scripts/<name>.ts` and let the project's `check` cover it ([modes.md](references/modes.md#script)).
4. Write code following [code-standards.md](references/code-standards.md), and the target's page: [cli.md](references/cli.md), [service.md](references/service.md), or [browser.md](references/browser.md).
5. Write tests following [testing.md](references/testing.md).
6. Verify: `pnpm fix`, then `pnpm check`, then `pnpm verify` before a release. In an existing repository, run its own checks. Fix every finding; never weaken a config to pass.

## References

| Read | When |
| --- | --- |
| [references/modes.md](references/modes.md) | Choosing a mode or target; writing a OneOff or Script |
| [references/project-setup.md](references/project-setup.md) | Choosing a layout or package structure, writing a project without the script, or changing dependencies, build, or scripts |
| [references/config-files.md](references/config-files.md) | Changing or explaining a tool's configuration, or adding one tool to an existing project |
| [references/code-standards.md](references/code-standards.md) | Writing or reviewing code: classes, typing, naming, imports, errors, logging, TSDoc |
| [references/testing.md](references/testing.md) | Writing or reviewing tests; choosing the tool for integration, end-to-end, performance, UX, or mutation tests |
| [references/cli.md](references/cli.md) | Building a command-line interface |
| [references/service.md](references/service.md) | Building an HTTP service, worker, or scheduled job |
| [references/browser.md](references/browser.md) | Building a browser app, with or without a UI framework |
| [references/profiles.md](references/profiles.md) | Workspaces, single-file bundles, CommonJS or dual packages, existing Biome setups, package verification |
| [references/examples.md](references/examples.md) | Refactoring functions into classes, decoding external data, or modeling outcomes as a union |

## Scope

Repository baseline (root files, `docs/` tree, CI, releases), quality-gate policy, language-agnostic architecture and package layout, documentation style, visual design, and test design and required test gates follow any standards the user has for those subjects. This skill supplies the TypeScript tools and mappings for them and stands alone when none exist.

User requirements override these defaults unless they break a core rule above; when they do, say so and ask.
