# Profiles

Adaptations of the default Node ESM project for other packaging needs and for existing repositories. These describe choices, not separately certified templates: verify the exact combination before delivery. Services are in [service.md](service.md), browser apps in [browser.md](browser.md).

## Single-File Bundles

For a host that loads one file without `node_modules`: a CI action, a serverless function, or an editor or tool plugin. Vite bundles the entry and its dependencies in SSR mode:

```typescript
/** @file Bundle the entry and its dependencies into one Node file. */

import { defineConfig } from "vite";

export default defineConfig({
  build: {
    ssr: "src/main.ts",
    target: "node24",
    sourcemap: true,
    // Keep dynamic imports in the one file
    rolldownOptions: { output: { codeSplitting: false } },
  },
  ssr: { noExternal: true },
});
```

- `build` becomes `vite build`; `tsc` still type-checks. Set `target` to the host's Node version.
- A host that calls a handler gets a thin exported adapter that decodes the event and calls a class.
- Files read through `import.meta.url` are not bundled. Test the bundle after copying it alone into an empty folder.
- Do not bundle libraries, CLIs published to npm, or services that ship with their dependencies.

## Workspaces

- One root `pnpm-lock.yaml` and `pnpm-workspace.yaml` with `packages: ["packages/*"]`; local dependencies use `workspace:*`.
- Each package owns its `src/`, `tests/`, exports, runtime dependencies, scripts, and `tsconfig.json`; consumers import the package's public API, never another package's `src/`.
- A root `tsconfig.base.json` holds the strict compiler options; package configs extend it and set `rootDir`, `outDir`, `lib`, and `types`. Relative `include` paths resolve from the file that declares them.
- Root scripts recurse: `"check": "pnpm -r run check"`, builds in topological order (`pnpm -r run build`). Use project references (`composite`, `tsc -b`) when build time warrants them; no Nx or Turborepo just because there are two packages. The root ESLint and Prettier configuration serves every package unchanged; each package keeps its own dependency-cruiser and knip configuration, whose paths start at `src/`.
- Typed ESLint's `projectService` needs every linted file in its nearest tsconfig; fix omissions rather than excluding files.

## CommonJS or Dual Packages

- Keep an existing CommonJS package CommonJS unless a migration is agreed. Use `module: "NodeNext"` with `"type": "commonjs"` (or `.cts`), and set `verbatimModuleSyntax: false`: with it on, `tsc` rejects `import`/`export` in CommonJS files instead of rewriting them to `require`, and the `import x = require()` form it wants is not erasable syntax. Keep `consistent-type-imports` in ESLint so type imports stay explicit.
- CommonJS output has no `import.meta` and no top-level `await`: end `src/main.ts` with `void Main.run(process.argv.slice(2));` and set `process.exitCode` inside `run`; resolve package files from `__dirname`, and keep scripts that need top-level `await` as `.mts` files.
- Node cannot run CommonJS TypeScript that uses `import` directly. In development, run `tsc -p tsconfig.build.json --watch` beside `node --watch dist/main.js`, in place of the `dev` script.
- Dual support needs separate ESM and CommonJS outputs, `exports` conditions (`import`, `require`, each with its own `types`), and tests of both `import` and `require` from a packed install. A single ESM build is not dual support.
- Adding `exports` to an existing package, or removing a deep import path, is a breaking change.

## Existing Biome Setups

Keep a working Biome lint and format setup when the user does not want a migration. Biome's type-aware coverage is partial: check the installed version for floating-promise and unsafe-`any` rules, and add typed ESLint for the missing ones or state the gap. Run `biome lint --error-on-warnings` and `biome format` as separate non-mutating checks; `biome check --write` is the fix task. Never run two formatters on the same files. New projects use ESLint and Prettier.

## Packaging Verification

`pnpm check` proves the source; these prove what ships. `pnpm package:check` packs the package, then publint checks its metadata and `attw` checks that its types resolve for ESM consumers. Before a release and when packaging changes, also install it:

1. Run `pnpm package:check`; inspect the file list of `reports/package.tgz` against `files`.
2. In a fresh temporary project, `npm install --ignore-scripts <tarball>`.
3. Library: import each `exports` entry, and type-check a consumer file against the shipped declarations.
4. CLI: run the installed `bin` from another working directory: help, version, success, and an error exit.
5. Run on the oldest Node major in `engines` as well as `.node-version`.

Shipped output never depends on source paths or devDependencies.

## Authoritative References

Checked 2026-12-24; consult the docs for the pinned versions before upgrading.

- [Node packages and modules](https://nodejs.org/api/packages.html), [Node type stripping](https://nodejs.org/api/typescript.html), [Node releases](https://nodejs.org/en/about/previous-releases)
- [pnpm settings](https://pnpm.io/settings), [frozen installs](https://pnpm.io/cli/install), [workspaces](https://pnpm.io/workspaces)
- [typescript-eslint configs](https://typescript-eslint.io/users/configs/), [Vitest](https://vitest.dev/guide/), [dependency-cruiser rules](https://github.com/sverweij/dependency-cruiser/blob/main/doc/rules-reference.md), [StrykerJS](https://stryker-mutator.io/docs/stryker-js/introduction/)
