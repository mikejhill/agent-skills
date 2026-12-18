# Project Setup

How to create and configure a FullProject: runtime, pnpm, repository layout, package structure, and the strict tool configuration. Every block here is copied from a project that passes `pnpm check`.

## Bootstrap

```bash
mkdir <project-name> && cd <project-name>
git init
echo "<current Node LTS version, e.g. 26.15.1>" > .node-version
pnpm init                              # Writes type, packageManager, and devEngines
printf 'allowBuilds:\n  esbuild: false\n' > pnpm-workspace.yaml
pnpm add -D -E typescript@6.0.3 @types/node@<exact version in the minimum Node major> eslint @eslint/js typescript-eslint \
  eslint-plugin-jsdoc @vitest/eslint-plugin prettier vitest @vitest/coverage-v8 dependency-cruiser tsx \
  @stryker-mutator/core @stryker-mutator/vitest-runner
pnpm add <runtime-dependency>          # Runtime dependencies, as needed
```

Then:

1. Edit package.json to match the one below: drop the generated `main`, `keywords`, `author`, and `license` (confirm the license with the user rather than keeping the default), and add `engines`, `files`, the scripts, and the target's `exports` or `bin`.
2. Add `tsconfig.json`, `tsconfig.build.json`, `eslint.config.mjs`, `vitest.config.ts`, `.dependency-cruiser.mjs`, `.prettierignore`, and `.gitignore` from this page.
3. Copy the source and test skeletons from [templates.md](templates.md); create other directories only when they are needed.
4. Run `pnpm install`, then `pnpm fix` and `pnpm check`.

**Versions.** Let `pnpm add -D -E` record exact versions. TypeScript stays on the newest 6.0.x until typescript-eslint's peer range includes TypeScript 7 (`npm view typescript-eslint peerDependencies`); then upgrade both together. Do not run the TypeScript 7 compiler beside TypeScript 6 for linting: two compilers can disagree on types. `@types/node` matches the oldest Node major in `engines`, so newer APIs fail the type check; a major-only spec (`@types/node@24`) is saved as a range even with `-E`, so give the exact version (`npm view @types/node@24 version`).

## Runtime and pnpm

- Node: the current Active LTS for new projects ([release schedule](https://nodejs.org/en/about/previous-releases)); exact version in `.node-version`, which version managers (fnm, nvm, mise) and `actions/setup-node` (`node-version-file`) read. Test any older majors that `engines` promises separately.
- pnpm: get it from an approved, version-pinned source (a version manager, a CI setup action, or `npm exec pnpm@<version>` in a sandbox). Corepack no longer ships with Node 25 and later; never install pnpm globally without the user's say-so.
- `packageManager` and `devEngines.packageManager` (written by `pnpm init`) record the exact pnpm version; pnpm 12 and later download and switch to it automatically, and CI setup actions read it.
- Initial installs and dependency changes update `pnpm-lock.yaml`; CI and verification run `pnpm install --frozen-lockfile`, where a mismatch is a failure, not a cue to regenerate.
- Dependency build scripts are off by default (pnpm 10+), and pnpm 12 fails the install when one is unreviewed. List each package that tries to run one in `pnpm-workspace.yaml` under `allowBuilds`: `false` when the package works without it (esbuild does), `true` only for a justified native build. A lockfile does not make install scripts safe.
- Upgrade deliberately: `pnpm update --latest <name>`, then `pnpm check`.

## Repository Layout

```text
project-name/
├── .github/                    # CI workflows
├── .gitignore
├── .node-version               # Exact Node version
├── .prettierignore
├── .dependency-cruiser.mjs     # Architecture rules
├── eslint.config.mjs
├── package.json                # Metadata, dependencies, scripts (the task runner)
├── pnpm-lock.yaml              # Always committed
├── pnpm-workspace.yaml         # pnpm settings (allowBuilds); workspace packages when there are several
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
│   ├── cli/                    # Delivery shell: argument parsing, routing to features, exit codes
│   └── shared/                 # Code two or more features use (error base classes)
├── tests/                      # Mirrors src/: tests/stats/core/stats-service.test.ts; setup.ts
│   └── fixtures/               # Static test data files
├── scripts/                    # Dev and maintenance scripts, not shipped
├── examples/                   # Runnable usage examples (libraries)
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

Do NOT create `.eslintrc*`, `tslint.json`, `.prettierrc*` with options the project does not need, `jest.config.*`, `.babelrc`, `ts-node` configs, `package-lock.json` or `yarn.lock` next to `pnpm-lock.yaml`, `.npmrc` holding settings that `pnpm-workspace.yaml` owns, or a root `index.ts` outside `src/`.

## Package Structure

Divide by feature, never by technical role at the top level; the stages and the dependency rule follow any architecture standards the user has. This is how they look in TypeScript. Size the structure to the code; never create empty folders.

| Stage | Shape |
| --- | --- |
| Flat (one feature, a few modules) | Files in `src/`, one per responsibility: `models.ts`, `errors.ts`, `stats-service.ts`, `file-text-source.ts`, `cli.ts`, `main.ts` |
| Features (a second capability, or ~10 modules) | `src/<feature>/` per feature with an `index.ts` public surface, plus `src/cli/` (or `ui/`, `api/`) as the delivery shell, `src/shared/`, and `src/main.ts` |
| Layers inside features (a feature with several adapters or ~10 modules) | That feature gets `core/` (domain values, use cases, ports) and `adapters/` subfolders, as in the [templates](templates.md) |
| Units | A feature becomes a pnpm workspace package when build time or reuse needs it ([profiles.md](profiles.md#workspaces)) |

- Never add top-level `controllers/`, `services/`, `repositories/`, `models/`, or `types/` folders.
- Inside a feature, dependencies point inward: `core/` imports only its own `core/`, `src/shared/`, the language, and `node:` built-ins without I/O (such as `node:util`). Adapters implement core ports. Only `src/main.ts` constructs concrete adapters.
- Other features, the delivery shell, and the entry points import a feature only through its `index.ts`. `src/shared/` imports no feature. No barrels beyond a feature's `index.ts` and the library's `src/index.ts`.
- File names are kebab-case and name one responsibility: `stats-service.ts`, `file-text-source.ts`. No `utils.ts`, `helpers.ts`, or `types.ts` grab bags.
- Relative imports use the emitted `.js` extension (`./models.js`); TypeScript resolves them to the source.

dependency-cruiser checks these rules on every `pnpm check`; its rules are written for any number of features, so adding a feature folder needs no configuration change.

## package.json

```json
{
  "name": "word-stats",
  "version": "0.1.0",
  "description": "Count lines and words in text files.",
  "type": "module",
  "packageManager": "pnpm@12.29.0",
  "devEngines": {
    "packageManager": {
      "name": "pnpm",
      "version": "12.29.0",
      "onFail": "download"
    }
  },
  "engines": {
    "node": ">=24"
  },
  "files": [
    "dist"
  ],
  "bin": {
    "word-stats": "./dist/main.js"
  },
  "types": "./dist/index.d.ts",
  "exports": {
    ".": {
      "types": "./dist/index.d.ts",
      "import": "./dist/index.js"
    }
  },
  "scripts": {
    "clean": "node -e \"require('node:fs').rmSync('dist', { recursive: true, force: true })\"",
    "build": "pnpm run clean && tsc -p tsconfig.build.json",
    "typecheck": "tsc",
    "lint": "eslint --max-warnings 0 .",
    "lint:fix": "eslint --fix .",
    "format": "prettier --write .",
    "format:check": "prettier --check .",
    "boundaries": "depcruise src",
    "test": "vitest run --coverage",
    "fix": "pnpm run format && pnpm run lint:fix",
    "check": "pnpm run format:check && pnpm run lint && pnpm run typecheck && pnpm run boundaries && pnpm run test && pnpm run build"
  },
  "devDependencies": {
    "@eslint/js": "10.0.1",
    "@stryker-mutator/core": "10.1.1",
    "@stryker-mutator/vitest-runner": "10.1.1",
    "@types/node": "24.19.5",
    "@vitest/coverage-v8": "5.1.2",
    "@vitest/eslint-plugin": "1.6.28",
    "dependency-cruiser": "18.9.1",
    "eslint": "10.17.0",
    "eslint-plugin-jsdoc": "65.8.5",
    "prettier": "3.10.3",
    "tsx": "4.23.16",
    "typescript": "6.0.3",
    "typescript-eslint": "8.76.0",
    "vitest": "5.1.2"
  }
}
```

- Libraries keep `exports` and `types`; CLIs keep `bin`; a service or app drops both and sets `"private": true`. Keep `files` to what ships.
- `engines` is the real supported range; widen it only with tests on each promised major.
- Shown versions are the ones verified with this page; `pnpm add -D -E` writes the current ones.

## pnpm-workspace.yaml

```yaml
allowBuilds:
  esbuild: false
```

## tsconfig.json

```json
{
  "compilerOptions": {
    "target": "ES2024",
    "lib": ["ES2024"],
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "types": ["node"],
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true,
    "noImplicitReturns": true,
    "noFallthroughCasesInSwitch": true,
    "noPropertyAccessFromIndexSignature": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "allowUnreachableCode": false,
    "allowUnusedLabels": false,
    "erasableSyntaxOnly": true,
    "verbatimModuleSyntax": true,
    "isolatedModules": true,
    "forceConsistentCasingInFileNames": true,
    "skipLibCheck": true,
    "noEmit": true
  },
  "include": ["src", "tests", "scripts", "vitest.config.ts"]
}
```

- `strict` does not enable every useful check; keep every option above.
- `erasableSyntaxOnly` forbids enums, namespaces, and constructor parameter properties, so the code runs under Node type stripping and stays plain JavaScript plus types.
- `skipLibCheck` skips third-party `.d.ts` files only; the project's own declarations are still checked.
- Do NOT downgrade an option to make a check pass. For one line, a described `// @ts-expect-error <reason>` is the only accepted suppression.

## tsconfig.build.json

```json
{
  "extends": "./tsconfig.json",
  "compilerOptions": {
    "noEmit": false,
    "rootDir": "src",
    "outDir": "dist",
    "declaration": true,
    "declarationMap": true,
    "sourceMap": true
  },
  "include": ["src"]
}
```

`pnpm build` cleans `dist/` first, because `tsc` does not delete output for removed sources.

## eslint.config.mjs

```javascript
import js from "@eslint/js";
import vitest from "@vitest/eslint-plugin";
import { defineConfig } from "eslint/config";
import jsdoc from "eslint-plugin-jsdoc";
import tseslint from "typescript-eslint";

export default defineConfig(
  {
    ignores: [
      "dist/",
      "coverage/",
      "reports/",
      ".stryker-tmp/",
      "eslint.config.mjs",
      ".dependency-cruiser.mjs",
    ],
  },
  {
    files: ["**/*.ts"],
    extends: [
      js.configs.recommended,
      tseslint.configs.strictTypeChecked,
      tseslint.configs.stylisticTypeChecked,
    ],
    plugins: { jsdoc },
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    settings: { jsdoc: { mode: "typescript" } },
    rules: {
      // Correctness and API contracts
      eqeqeq: "error",
      "no-console": "error",
      complexity: ["error", 10],
      "max-depth": ["error", 3],
      "@typescript-eslint/explicit-function-return-type": [
        "error",
        { allowExpressions: true, allowTypedFunctionExpressions: true },
      ],
      "@typescript-eslint/explicit-module-boundary-types": "error",
      "@typescript-eslint/consistent-type-imports": "error",
      "@typescript-eslint/consistent-type-exports": "error",
      "@typescript-eslint/switch-exhaustiveness-check": "error",
      "@typescript-eslint/naming-convention": [
        "error",
        {
          selector: "default",
          format: ["camelCase"],
          leadingUnderscore: "forbid",
        },
        {
          selector: "variable",
          modifiers: ["const"],
          format: ["camelCase", "UPPER_CASE", "PascalCase"],
        },
        {
          selector: "parameter",
          format: ["camelCase"],
          leadingUnderscore: "allow",
        },
        { selector: "typeLike", format: ["PascalCase"] },
        {
          selector: "interface",
          format: ["PascalCase"],
          custom: { regex: "^I[A-Z]", match: false },
        },
        { selector: "import", format: ["camelCase", "PascalCase"] },
        {
          selector: ["objectLiteralProperty", "typeProperty"],
          modifiers: ["requiresQuotes"],
          format: null,
        },
      ],
      // Documentation
      "jsdoc/require-file-overview": "error",
      "jsdoc/require-jsdoc": [
        "error",
        {
          publicOnly: false,
          checkConstructors: false,
          require: {
            ClassDeclaration: true,
            FunctionDeclaration: true,
            MethodDefinition: true,
          },
          contexts: [
            "TSInterfaceDeclaration",
            "TSTypeAliasDeclaration",
            "TSMethodSignature",
          ],
        },
      ],
      "jsdoc/check-tag-names": "error",
      "jsdoc/no-types": "error",
      "jsdoc/empty-tags": "error",
      "jsdoc/no-blank-block-descriptions": "error",
    },
  },
  {
    files: ["tests/**/*.ts"],
    extends: [vitest.configs.recommended],
    rules: {
      "vitest/consistent-test-it": ["error", { fn: "it" }],
      "vitest/no-disabled-tests": "error",
      "vitest/no-focused-tests": "error",
    },
  },
);
```

| Rule group | Enforces |
| --- | --- |
| `strictTypeChecked` | No `any` flows, floating or misused promises, unnecessary conditions, unsafe assertions, `@ts-ignore` |
| `stylisticTypeChecked` | Consistent type and nullish idioms |
| Explicit return and boundary types | Annotated contracts on every function |
| `naming-convention` | camelCase members, PascalCase types, no `I` prefix |
| `complexity`, `max-depth` | Small methods, at most 3 levels of nesting |
| `no-console` | Output through injected writers or a logger |
| `jsdoc/*` | File comment, TSDoc on every class, method, function, interface, and type alias |
| `vitest/*` | No focused or skipped tests, consistent `it` |

Formatting, naming, return types, documentation presence, and `console` bans are enforced here; don't restate them as instructions, fix what ESLint reports. typescript-eslint can change the strict sets in minor releases: pin it, and read the release notes when upgrading. A rule that genuinely does not fit is turned off for that rule only, with a comment giving the reason; per-line `eslint-disable-next-line <rule> -- <reason>` names the rule and the reason.

## Prettier

`.prettierignore`:

```text
dist/
coverage/
pnpm-lock.yaml
```

Use Prettier's defaults; add options only for an existing project convention. Prettier 3 also skips everything in `.gitignore`.

## vitest.config.ts

```typescript
/** @file Vitest configuration: test discovery, isolation, and the coverage floor. */

import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["tests/**/*.test.ts"],
    setupFiles: ["tests/setup.ts"],
    restoreMocks: true,
    unstubEnvs: true,
    unstubGlobals: true,
    sequence: { shuffle: true },
    coverage: {
      provider: "v8",
      include: ["src/**/*.ts"],
      exclude: ["src/main.ts"],
      reporter: ["text", "lcov"],
      thresholds: { lines: 90, branches: 90, functions: 90, statements: 90 },
    },
  },
});
```

`tests/setup.ts` ([templates](templates.md#testssetupts)) restores real timers after each test, which no Vitest option does. `src/main.ts` is excluded from coverage the way Python excludes its `__main__` guard: it only wires objects, and the packed-install check covers it.

## .dependency-cruiser.mjs

```javascript
/** @file Architecture rules: features are independent slices, and each feature's core depends on nothing outside it. */

/** @type {import("dependency-cruiser").IConfiguration} */
export default {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      from: {},
      to: { circular: true },
    },
    {
      name: "core-is-independent",
      comment:
        "A feature's core (domain and use cases) imports only its own core and shared code.",
      severity: "error",
      from: { path: "^src/([^/]+)/core/" },
      to: { path: "^src/", pathNot: "^src/$1/core/|^src/shared/" },
    },
    {
      name: "features-through-public-surface",
      comment:
        "Code in one folder imports another feature only through that feature's index.ts, never its internals.",
      severity: "error",
      from: { path: "^src/([^/]+)/" },
      to: {
        path: "^src/[^/]+/.+",
        pathNot: "^src/$1/|^src/shared/|^src/[^/]+/index\\.ts$",
      },
    },
    {
      name: "entry-points-through-public-surface",
      comment:
        "main.ts and index.ts import features only through their index.ts; the cli/ shell and shared/ are open to them.",
      severity: "error",
      from: { path: "^src/[^/]+\\.ts$" },
      to: {
        path: "^src/[^/]+/.+",
        pathNot: "^src/(cli|shared)/|^src/[^/]+/index\\.ts$",
      },
    },
    {
      name: "adapters-are-isolated",
      comment:
        "An adapter never imports another adapter or the delivery shell.",
      severity: "error",
      from: { path: "^src/([^/]+)/adapters/([^/]+)" },
      to: {
        path: "^src/[^/]+/adapters/|^src/cli/",
        pathNot: "^src/$1/adapters/$2(/|$)",
      },
    },
    {
      name: "shared-is-a-leaf",
      comment:
        "Shared code imports no feature, delivery, or composition-root code.",
      severity: "error",
      from: { path: "^src/shared/" },
      to: { path: "^src/", pathNot: "^src/shared/" },
    },
    {
      name: "no-dev-deps-in-src",
      severity: "error",
      from: { path: "^src/" },
      to: { dependencyTypes: ["npm-dev"], dependencyTypesNot: ["type-only"] },
    },
    {
      name: "no-undeclared-deps",
      severity: "error",
      from: {},
      to: {
        dependencyTypes: [
          "unknown",
          "undetermined",
          "npm-no-pkg",
          "npm-unknown",
        ],
      },
    },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: true,
    tsConfig: { fileName: "tsconfig.json" },
    enhancedResolveOptions: {
      exportsFields: ["exports"],
      conditionNames: ["import", "require", "node", "default"],
    },
  },
};
```

The rules cover the feature layout with layers inside features: each feature's `core/` depends only on itself and `shared/`; folders reach other features only through `index.ts`; adapters stay isolated; `shared/` is a leaf. `cli/` is the delivery shell, open to the entry points. For the flat stage, replace them with one rule that keeps the domain files from importing the adapter and CLI files.

## stryker.config.json

```json
{
  "$schema": "./node_modules/@stryker-mutator/core/schema/stryker-schema.json",
  "plugins": ["@stryker-mutator/vitest-runner"],
  "testRunner": "vitest",
  "mutate": ["src/**/*.ts", "!src/main.ts", "!src/index.ts"],
  "reporters": ["clear-text", "html", "json"],
  "thresholds": {
    "high": 90,
    "low": 80,
    "break": null
  },
  "incremental": true
}
```

- `plugins` must name the runner: pnpm's strict `node_modules` hides it from Stryker's plugin discovery.
- Mutation runs asynchronously (a scheduled CI job and an advisory diff run), never in `pnpm check`. Run it locally with `pnpm exec stryker run`; reports land in `reports/mutation/`.

## Scripts

- Every repeatable command (quality gates, codegen, data refresh, release steps) is a package.json script, so humans, agents, and CI run the same thing.
- `check` never writes files; `fix` applies formatting and lint fixes. Keep each step runnable on its own.
- Scripts are portable: Node built-ins instead of `rm`, `cp`, inline `VAR=value`, or shell globs.
- CI runs `pnpm install --frozen-lockfile` then `pnpm check`.

## Tools by Suite

| Need | Tool |
| --- | --- |
| Unit and integration tests, coverage | Vitest, `@vitest/coverage-v8` |
| Property-based tests | fast-check |
| Browser end-to-end tests | Playwright |
| Mutation testing | StrykerJS with `@stryker-mutator/vitest-runner` |
| Architecture boundaries | dependency-cruiser |
| Dependency audit | `pnpm audit --prod` |

Add a tool only when its suite applies to the project.

## Verification

After generating or changing code:

```bash
pnpm install --frozen-lockfile   # Or pnpm install after a dependency change
pnpm fix                         # Format and auto-fix lint
pnpm check                       # format, lint, types, boundaries, tests + coverage, build: must all pass
```

Fix findings in the code. Never loosen `tsconfig.json`, ESLint rules, boundaries, or coverage thresholds to get a green run.

## .gitignore

```text
node_modules/
dist/
coverage/
reports/
.stryker-tmp/
*.tsbuildinfo
.env
```
