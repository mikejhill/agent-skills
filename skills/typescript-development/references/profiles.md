# Profiles

Adaptations of the default Node ESM project for other targets and for existing repositories. These describe choices, not separately certified templates: verify the exact framework and runtime combination before delivery.

## Browser and Vite

- Build with Vite or the framework's own tooling; `tsc --noEmit` still type-checks.
- App tsconfig: `module: "ESNext"`, `moduleResolution: "Bundler"`, `lib: ["ES2024", "DOM", "DOM.Iterable"]`, `noEmit: true`, the framework's `jsx` setting. Keep the strict options from [project-setup.md](project-setup.md#tsconfigjson).
- Node-side files (`vite.config.ts`, `vitest.config.ts`, scripts) get a separate Node tsconfig with `types: ["node"]`; never copy Bundler resolution into unbundled Node output.
- Add the framework's ESLint plugin (React hooks, Vue, Svelte) and an accessibility plugin for its markup; extend `files` to `**/*.tsx` or the framework's extension.
- Component tests: Vitest with jsdom or happy-dom only where DOM behaviour matters. End to end: Playwright against the built app; jsdom does not replace a real browser.
- Features stay the top-level folders; inside a feature, `core/` holds state and rules, `adapters/` API clients and storage, and `ui/` its components. The dependency-cruiser rules apply unchanged.

## Workspaces

- One root `pnpm-lock.yaml` and `pnpm-workspace.yaml` with `packages: ["packages/*"]`; local dependencies use `workspace:*`.
- Each package owns its `src/`, `tests/`, exports, runtime dependencies, scripts, and `tsconfig.json`; consumers import the package's public API, never another package's `src/`.
- A root `tsconfig.base.json` holds the strict compiler options; package configs extend it and set `rootDir`, `outDir`, `lib`, and `types`. Relative `include` paths resolve from the file that declares them.
- Root scripts recurse: `"check": "pnpm -r run check"`, builds in topological order (`pnpm -r run build`). Use project references (`composite`, `tsc -b`) when build time warrants them; no Nx or Turborepo just because there are two packages.
- Typed ESLint's `projectService` needs every linted file in its nearest tsconfig; fix omissions rather than excluding files.

## CommonJS or Dual Packages

- Keep an existing CommonJS package CommonJS unless a migration is agreed. Use `module: "NodeNext"` with `"type": "commonjs"` (or `.cts`), and set `verbatimModuleSyntax: false`: with it on, `tsc` rejects `import`/`export` in CommonJS files instead of rewriting them to `require`, and the `import x = require()` form it wants is not erasable syntax. Keep `consistent-type-imports` in ESLint so type imports stay explicit.
- CommonJS output has no `import.meta` and no top-level `await`: resolve package files from `__dirname`, and keep scripts that need top-level `await` as `.mts` files.
- Dual support needs separate ESM and CommonJS outputs, `exports` conditions (`import`, `require`, each with its own `types`), and tests of both `import` and `require` from a packed install. A single ESM build is not dual support.
- Adding `exports` to an existing package, or removing a deep import path, is a breaking change.

## Existing Biome Setups

Keep a working Biome lint and format setup when the user does not want a migration. Biome's type-aware coverage is partial: check the installed version for floating-promise and unsafe-`any` rules, and add typed ESLint for the missing ones or state the gap. Run `biome lint --error-on-warnings` and `biome format` as separate non-mutating checks; `biome check --write` is the fix task. Never run two formatters on the same files. New projects use ESLint and Prettier.

## Packaging Verification

`pnpm check` proves the source; these prove what ships. Run them for libraries and CLIs before a release and when packaging changes.

1. `pnpm build`, then `pnpm pack --pack-destination <temp dir>`; inspect the tarball's file list against `files`.
2. In a fresh temporary project, `npm install --ignore-scripts <tarball>`.
3. Library: import each `exports` entry, and type-check a consumer file against the shipped declarations.
4. CLI: run the installed `bin` from another working directory: help, version, success, and an error exit.
5. Run on the oldest Node major in `engines` as well as `.node-version`.

Never rely on tsx, source paths, or `paths` aliases in shipped output: `paths` changes type resolution only, not emitted imports.

## Authoritative References

Checked 2026-12-18; consult the docs for the pinned versions before upgrading.

- [Node packages and modules](https://nodejs.org/api/packages.html), [Node type stripping](https://nodejs.org/api/typescript.html), [Node releases](https://nodejs.org/en/about/previous-releases)
- [pnpm settings](https://pnpm.io/settings), [frozen installs](https://pnpm.io/cli/install), [workspaces](https://pnpm.io/workspaces)
- [typescript-eslint configs](https://typescript-eslint.io/users/configs/), [Vitest](https://vitest.dev/guide/), [dependency-cruiser rules](https://github.com/sverweij/dependency-cruiser/blob/main/doc/rules-reference.md), [StrykerJS](https://stryker-mutator.io/docs/stryker-js/introduction/)
