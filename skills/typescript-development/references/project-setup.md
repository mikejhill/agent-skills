# Project Setup

How to create a FullProject. What each configuration file enforces is in [config-files.md](config-files.md).

**Contents:** [Bootstrap](#bootstrap), [Runtime and pnpm](#runtime-and-pnpm), [Dependency Management](#dependency-management), [Repository Layout](#repository-layout), [Package Structure](#package-structure), [Build](#build), [Scripts](#scripts), [Verification](#verification)

## Bootstrap

Run the script as `SKILL.md` shows. A worker or scheduled job uses the `service` target. Then:

1. Merge each file listed under `kept` by hand.
2. Write the current Node LTS version to `.node-version`, and run `git init` if there is no repository.
3. Replace the sample feature (`stats/`, `notes/`, or `word-count/`) with the real one, tests included. With `--config-only` there is no sample: the checks pass once the source has its entry file (and `index.html` for a browser app) and tests. Add back a tool that existing tests or scripts import, such as fast-check, autocannon, or `@axe-core/playwright`.
4. Add `license` to `package.json` after the user confirms which one.
5. Run `pnpm install`, then `pnpm fix` and `pnpm check`. Remove a tool knip reports as unused, such as fast-check before the first property test.

### Without the Script

Write the files yourself, and never overwrite an existing one: everything in `assets/common/`, then the target's folder (`assets/cli/`, `assets/service/`, or `assets/browser/`). There is no need to read the script. Include the dotfiles, which file searches often hide: `.gitignore`, `.gitattributes`, `.editorconfig`, `.prettierignore`, and `.dependency-cruiser.mjs`, plus `.env.example` for a service. Then make the target's changes. When a script goes, its step in `check` or `verify` goes too.

| Target | Changes |
| --- | --- |
| CLI alone | No `src/index.ts`, also in `knip.json`, and no `TextStats` export in `src/stats/index.ts`. In `package.json`, no `exports`, `types`, `attw` step, or `@arethetypeswrong/cli` |
| Library alone | No `src/main.ts`, `src/cli/`, `tests/cli/`, `tests/e2e/`, or `UsageError`. In `package.json`, no `bin`, `dev`, or `test:e2e` |
| Browser app | No `tsconfig.build.json`. Point `.dependency-cruiser.mjs` at `tsconfig.app.json`. In `eslint.config.mjs`, import `eslint-plugin-playwright` as `playwright` and add its `flat/recommended` config for `**/tests/e2e/**/*.spec.ts` |
| Scripts only | From `common/` and `cli/`, only the ignore, editor, ESLint, knip, `tsconfig.json`, and `package.json` files. `check` runs format, lint, types, and knip; drop the other scripts and their tools, but keep `vitest`, which the ESLint plugin needs |
| Configuration only | No `src/`, `scripts/`, `index.html`, or tests except `tests/setup.ts`. In `package.json`, no `test:e2e`, `test:performance`, `test:load`, or the tools only they use |

### Versions

The copied versions work together. Upgrade them with `pnpm update --latest '!typescript' '!@types/node'`, which leaves out two. TypeScript stays on the newest 6.0.x until typescript-eslint's peer range includes TypeScript 7 (`npm view typescript-eslint peerDependencies`); then upgrade both together. Do not run two compilers: they can disagree on types. `@types/node` matches the oldest Node major in `engines`, so newer APIs fail the type check. Record exact versions (`pnpm add -D -E <name>@<version>`): a major-only spec such as `@types/node@24` is saved as a range even with `-E`.

## Runtime and pnpm

- Node: the current Active LTS for new projects ([release schedule](https://nodejs.org/en/about/previous-releases)); exact version in `.node-version`, which version managers and `actions/setup-node` (`node-version-file`) read. Test any older majors that `engines` promises separately.
- pnpm: get it from an approved, version-pinned source (a version manager, a CI setup action, or `npm exec pnpm@<version>` in a sandbox). Corepack no longer ships with Node 25 and later; never install pnpm globally without the user's say-so.
- `packageManager` and `devEngines.packageManager` record the exact pnpm version; pnpm 12 and later download and switch to it automatically.

## Dependency Management

- Runtime needs go in `dependencies`; everything else in `devDependencies` with an exact version. A library's runtime dependencies use caret ranges, and a framework it plugs into is a `peerDependency`.
- Prefer a Node built-in, then a package the project already has, then a widely used, maintained, typed package. Zod, pino, and Fastify are the defaults for their jobs.
- Dependency changes update `pnpm-lock.yaml`; CI runs `pnpm install --frozen-lockfile`, where a mismatch is a failure, not a cue to regenerate.
- Build scripts of dependencies stay off unless reviewed ([config-files.md](config-files.md#pnpm-workspaceyaml)). A lockfile does not make install scripts safe.
- Upgrade deliberately: `pnpm update --latest <name>`, then `pnpm check`. Audit with `pnpm audit --prod`.

## Repository Layout

```text
project-name/
├── .github/                    # CI workflows
├── .gitignore
├── .node-version               # Exact Node version
├── .prettierignore
├── .dependency-cruiser.mjs     # Architecture rules
├── .editorconfig, .gitattributes  # LF endings and indentation everywhere
├── eslint.config.mjs
├── knip.json                   # Unused files, exports, dependencies
├── package.json                # Metadata, dependencies, scripts (the task runner)
├── pnpm-lock.yaml              # Always committed
├── stryker.config.json         # Mutation testing
├── tsconfig.json               # Strict checking of src, tests, scripts, and configs
├── tsconfig.build.json         # Emit settings for shipped source only
├── vitest.config.ts
├── README.md                   # Root files and docs/ follow the repository's baseline
├── src/
│   ├── index.ts                # Public API (libraries)
│   ├── main.ts                 # Composition root and executable entry (CLI, service)
│   ├── <feature>/              # One folder per feature, e.g. stats/
│   │   ├── index.ts            # The feature's public surface
│   │   ├── core/               # Domain values, use cases, ports
│   │   └── adapters/           # One technology per adapter, implementing core ports
│   ├── cli/, api/, worker/, or ui/  # Delivery shell: parse input, route to features, render results
│   └── shared/                 # Code two or more features use (error base classes)
├── tests/                      # Mirrors src/: tests/stats/core/stats-service.test.ts; setup.ts
│   ├── integration/            # Tests that need containers or services
│   ├── e2e/                    # Tests of the built artifact
│   ├── performance/            # Budgets (*.bench.ts)
│   ├── support/                # Shared fakes, builders, harness classes
│   └── fixtures/               # Static test data files
├── scripts/                    # Dev and maintenance scripts, not shipped
├── examples/                   # Runnable usage examples (libraries); add to tsconfig include
└── dist/, coverage/, reports/  # Generated; gitignored
```

### Placement Rules

| Asset | Location |
| --- | --- |
| Shipped source | `src/`, never at the root or in `scripts/` |
| Package data read at runtime | Inside `src/` or a listed `files` folder, resolved from `import.meta.url` |
| Tests | `tests/`, mirroring `src/`, named `<module>.test.ts` |
| Test data files | `tests/fixtures/` |
| Helper scripts | `scripts/<name>.ts` ([modes.md](modes.md#script)); frequent ones become package.json scripts |
| Tool configuration | One conventional file per tool at the root, as in the tree |
| Local secrets | `.env` (gitignored); document variables in `.env.example` |
| Build output and reports | Never committed (`dist/`, `coverage/`, `reports/`, `.stryker-tmp/`) |

Do NOT create `.eslintrc*`, `tslint.json`, `.prettierrc*`, `jest.config.*`, `.babelrc`, `nodemon.json`, `ts-node` configs, `package-lock.json` or `yarn.lock` next to `pnpm-lock.yaml`, `.npmrc` holding settings that `pnpm-workspace.yaml` owns, or a root `index.ts` outside `src/`.

## Package Structure

Divide by feature, never by technical role at the top level; the stages and the dependency rule follow any architecture standards the user has. This is how they look in TypeScript. Size the structure to the code; never create empty folders.

| Stage | Shape |
| --- | --- |
| Flat (one feature, a few modules) | Files in `src/`, one per responsibility: `models.ts`, `errors.ts`, `stats-service.ts`, `file-text-source.ts`, `cli.ts`, `main.ts` |
| Features (a second capability, or ~10 modules) | `src/<feature>/` per feature with an `index.ts` public surface, plus `src/cli/` (or `api/`, `worker/`, `ui/`) as the delivery shell, `src/shared/`, and `src/main.ts` |
| Layers inside features (a feature with several adapters or ~10 modules) | That feature gets `core/` (domain values, use cases, ports) and `adapters/` subfolders, as in [assets/cli/src/stats/](../assets/cli/src/stats/index.ts) |
| Units | A feature becomes a pnpm workspace package when build time or reuse needs it ([profiles.md](profiles.md#workspaces)) |

- Never add top-level `controllers/`, `services/`, `repositories/`, `models/`, or `types/` folders.
- Inside a feature, dependencies point inward: `core/` imports only its own `core/`, `src/shared/`, the language, and `node:` built-ins without I/O (such as `node:util`; enforced). Adapters implement core ports. Only `src/main.ts` constructs concrete adapters.
- Other features, the delivery shell, and the entry points import a feature only through its `index.ts`. `src/shared/` imports no feature. No barrels beyond a feature's `index.ts` and the library's `src/index.ts`.
- File names are kebab-case and name one responsibility: `stats-service.ts`, `file-text-source.ts`. No `utils.ts`, `helpers.ts`, or `types.ts` grab bags.
- Relative imports use the source's `.ts` extension (`./models.ts`), so Node runs the source directly; `tsc` rewrites them to `.js`.

dependency-cruiser checks these rules on every `pnpm check`; its rules are written for any number of features, so adding a feature folder needs no configuration change.

## Build

| Output | Tool | Notes |
| --- | --- | --- |
| Node library, CLI, service, worker | `tsc -p tsconfig.build.json` | One output file per source file, with declarations and source maps. `clean` runs first because `tsc` keeps output of deleted sources |
| Browser app | Vite | [browser.md](browser.md) |
| One self-contained file | Vite in SSR mode | [profiles.md](profiles.md#single-file-bundles) |

Do not add webpack, Rollup, Babel, tsup, or a second bundler. Only `dist/` ships; it is never committed, except where a host loads it from the repository (GitHub Actions).

## Scripts

package.json scripts are the task runner; no Make, Gulp, or Nx.

| Script | Does | Runs |
| --- | --- | --- |
| `dev` | Run from source, restarting on change | Locally |
| `fix` | Lint fixes, then formatting | Before every commit |
| `check` | Format, lint, types, boundaries, unused code, unit tests with coverage, build | Before every commit, and in CI |
| `verify` | `check`, end-to-end tests, package checks | In CI, and before a release |
| `test:performance`, `test:load` | Budgets | On a schedule or on demand |
| `test:mutation` | Mutation score | On a schedule; never a merge gate |

- Every repeatable command (codegen, data refresh, release steps) is a script, so humans, agents, and CI run the same thing.
- `check` never changes source files. It replaces `dist/` and `coverage/`.
- Scripts are portable: Node built-ins instead of `rm`, `cp`, inline `VAR=value`, or arguments in single quotes.

## Verification

After generating or changing code:

```bash
pnpm install --frozen-lockfile   # Or pnpm install after a dependency change
pnpm fix
pnpm check
pnpm verify                      # When the entry point, build, or packaging changed
```

Fix findings in the code. Never loosen `tsconfig.json`, ESLint rules, boundaries, or coverage thresholds to get a green run.
