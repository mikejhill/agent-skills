# TypeScript Development Modes

## Mode Selection

Use these rules when the user does not choose a mode:

| Signal in the request | Mode |
| --- | --- |
| "snippet", "one-liner", type question, inline answer | OneOff |
| "script", single file, automation or maintenance task | Script |
| "package", "library", "CLI", "service", "app", multi-file, tests, or anything long-lived | FullProject |
| Ambiguous | FullProject |

Promote a Script to a FullProject module once it needs a second file, tests, or more than ~300 lines.

## Targets

| Target | Entry | Build and run | Prove it works | Skeleton |
| --- | --- | --- | --- | --- |
| Library | `src/index.ts`, no `main.ts` | `tsc` with declarations; explicit `exports` | `pnpm package:check`, then a packed install | `assets/cli/` |
| CLI | `src/main.ts`, `src/cli/` | `tsc`; `bin` points at `dist/main.js` | End-to-end test of the built entry point | `assets/cli/`, [cli.md](cli.md) |
| HTTP service | `src/main.ts`, `src/api/` | `tsc`; `node dist/main.js` | End-to-end start, request, and SIGTERM; load budget | `assets/service/`, [service.md](service.md) |
| Worker or scheduled job | `src/main.ts`, `src/worker/` | `tsc`; `node dist/main.js` | Integration test against a real broker or store | [service.md](service.md#structure) |
| Browser app | `src/main.ts`, `src/ui/` | Vite | Playwright and axe against the built app | `assets/browser/`, [browser.md](browser.md) |
| Single-file bundle (CI action, serverless function, plugin) | What the host loads | Vite in SSR mode | Run the bundle from an empty folder | [profiles.md](profiles.md#single-file-bundles) |
| Several packages | Each package's own | Each package's own | Each package's own | [profiles.md](profiles.md#workspaces) |

A project can be several targets; the project in `assets/cli/` is also a library.

## OneOff

- A few lines; no classes, file comments, or scaffolding. A small function is fine here.
- Annotate function parameters and returns; no `any` or unchecked casts.
- Prefer built-ins (`node:fs/promises`, `node:path`, `Array` methods, `structuredClone`).
- `console.log` is fine here.

## Script

A single file in a project's `scripts/` folder, for tasks that do not ship in the package.

- Run with `node scripts/<name>.ts`. Node strips the types without checking them, so `pnpm check` is what type-checks and lints the script.
- It may import the project's source by its `.ts` path (`../src/stats/index.ts`) and any devDependency. No inline installs.
- All core rules apply. The behavior is in a class, and the last line starts it: `process.exitCode = await new LoadTest(budget).run();`.
- Parse arguments with `node:util` `parseArgs`, as in [cli.md](cli.md).
- Expose a frequently used script as a package.json script: `"refresh-data": "node scripts/refresh-data.ts"`.

**No project:** keep related scripts in one small project that has `scripts/` and no `src/` or `tests/`. Use the files in `assets/common/` and `assets/cli/` without the dependency-cruiser, build, Vitest, and Stryker ones or their dependencies (keep `vitest` and its ESLint plugin, which the ESLint configuration loads), rename the `dot-<name>` files to `.<name>`, point `knip.json` at `scripts/`, and check what applies:

```json
{
  "private": true,
  "scripts": {
    "check": "pnpm run format:check && pnpm run lint && pnpm run typecheck && pnpm run unused"
  }
}
```

A script that needs tests has outgrown this: move its logic into a FullProject's `src/`.

For a single throwaway-sized file that must stand alone, name it `<name>.mts`, use only `node:` built-ins, and type-check it from a temporary install:

```bash
npm install --prefix <temp-dir> typescript@6.0.3 @types/node@24
<temp-dir>/node_modules/.bin/tsc --noEmit --strict --noUncheckedIndexedAccess --erasableSyntaxOnly \
  --target es2024 --module nodenext --types node --typeRoots <temp-dir>/node_modules/@types <name>.mts
node <name>.mts
```

## FullProject

- `src/` and `tests/` layout, with `package.json`, `.node-version`, and `pnpm-lock.yaml` committed.
- Development tools as exact-pinned devDependencies; runtime dependencies in `dependencies`.
- `pnpm check` passes clean, with the coverage floor enforced.
- Business logic in classes inside feature folders; `src/main.ts` wires the application.

Setup: [project-setup.md](project-setup.md). Configuration: [config-files.md](config-files.md).
