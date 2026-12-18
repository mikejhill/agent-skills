# TypeScript Development Modes

## Mode Selection

Use these rules when the user does not choose a mode:

| Signal in the request | Mode |
| --- | --- |
| "snippet", "one-liner", type question, inline answer | OneOff |
| "script", single file, automation task inside an existing project | Script |
| "package", "library", "CLI", "service", "app", multi-file, tests, or anything long-lived | FullProject |
| Ambiguous | FullProject |

Promote a Script to a FullProject module once it needs a second file, tests, or more than ~300 lines.

## Targets

| Target | Build | Notes |
| --- | --- | --- |
| Library | `tsc` with declarations, explicit `exports` | Public API only through `src/index.ts` |
| CLI | `tsc`, `bin` pointing at `dist/main.js` | [cli.md](cli.md) |
| Service | `tsc`, run `node dist/main.js` | Injected structured logger, graceful shutdown |
| Browser | Vite (or the framework's build), `tsc` for type checks only | [profiles.md](profiles.md#browser-and-vite) |

A project can be several targets (a library with a CLI); the template in [templates.md](templates.md) is both.

## OneOff

- A few lines; no classes, file comments, or scaffolding.
- Typed: annotate function parameters and returns; no `any` or unchecked casts.
- Prefer built-ins (`node:fs/promises`, `node:path`, `Array` methods, `structuredClone`).
- `console.log` is fine here.

## Script

A single file inside a project's `scripts/` folder, for development or maintenance tasks that do not ship in the package.

- Run with `node scripts/<name>.ts`: current Node LTS strips types natively. Native stripping does not type-check, read `tsconfig.json`, or rewrite import paths, so keep to erasable syntax (`erasableSyntaxOnly` enforces it) and import only packages and `node:` built-ins, never relative `.ts` files. Use `pnpm exec tsx scripts/<name>.ts` only when the script needs something stripping cannot run.
- Add `scripts` to the root `tsconfig.json` `include`, so `pnpm check` type-checks and lints the script with everything else.
- Dependencies are the project's own devDependencies; no inline installs.
- All core rules apply: file comment, classes for stateful work, TSDoc, strict typing, stdout for data and stderr for diagnostics. Top-level `await` is allowed in a script's entry.
- Expose a frequently used script as a package.json script: `"refresh-data": "node scripts/refresh-data.ts"`.
- No project yet? Create a minimal FullProject rather than an unchecked loose file: a script outside any config gets no type checking.

## FullProject

- `src/` and `tests/` layout, `package.json` with `packageManager`, `.node-version`, and `pnpm-lock.yaml` committed.
- Dev tools as exact-pinned devDependencies; runtime dependencies in `dependencies`.
- Scripts `check` and `fix` exist; `pnpm check` passes clean.
- Business logic in classes inside feature folders (`src/<feature>/`); `src/main.ts` wires the application.
- Vitest tests in `tests/` with the coverage floor enforced.

Setup and configuration: [project-setup.md](project-setup.md). File skeletons: [templates.md](templates.md).
