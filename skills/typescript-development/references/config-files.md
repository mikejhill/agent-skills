# Configuration Files

What each configuration file enforces, and what may change in it. The files themselves are in `assets/`; copy them as [project-setup.md](project-setup.md#bootstrap) describes, and keep every rule in them. In an existing repository, use them as the reference for a rule the project lacks.

Versions in the `package.json` files were verified together on 2026-12-24; `npm view <package> version` shows the current one.

## package.json

[CLI and library](../assets/cli/package.json), [service](../assets/service/package.json), [browser app](../assets/browser/package.json).

- The CLI package is also a library. To keep only one:

| Target | Remove from `package.json` | Remove elsewhere |
| --- | --- | --- |
| CLI alone | `exports`, `types`, the `attw` step of `package:check`, and `@arethetypeswrong/cli` | `src/index.ts`, also from `knip.json`; the type exports in `src/stats/index.ts` only it used |
| Library alone | `bin`, `dev`, `test:e2e`, and the end-to-end step of `verify` | `src/main.ts`, `src/cli/`, `tests/cli/`, `tests/e2e/`, and `UsageError` in `src/shared/errors.ts` and `src/index.ts` |

- `engines` is the real supported range; widen it only with tests on each promised major.
- Add `license` after the user confirms which one.

## tsconfig.json

[Strict checking](../assets/common/tsconfig.json) of source, tests, scripts, and configuration; [tsconfig.build.json](../assets/common/tsconfig.build.json) emits shipped source only.

- `strict` does not enable every useful check; keep every option in the file.
- `erasableSyntaxOnly` lets Node run the source directly (`node src/main.ts`), with no development runner.
- `rewriteRelativeImportExtensions` lets source import `./models.ts` and emits `./models.js`.
- Never downgrade an option to make a check pass. A described `// @ts-expect-error <reason>` on one line is the only accepted suppression.
- A browser app replaces it with [four files](../assets/browser/tsconfig.json), so browser code cannot use Node types and the reverse.

## eslint.config.mjs

[One file](../assets/common/eslint.config.mjs) for every target.

| Rule group | Enforces |
| --- | --- |
| `CLASS_FIRST` | No top-level functions, function-valued constants, or module-level `let`; `#private` over `private` |
| `NO_IMPORT_TIME_WORK`, `ONE_START_STATEMENT` | Modules only declare; module constants hold plain data, with no calls; an entry file has one start statement. Static field initializers also run at import and are not checked: keep them to constants and schemas |
| `class-methods-use-this` | A method that ignores its instance is `static`, unless its class implements an interface |
| `strictTypeChecked`, `no-unsafe-type-assertion`, `strict-boolean-expressions` | No `any` flows, floating promises, unchecked casts, or truthiness checks on anything but a boolean: write `count > 0`, `name !== undefined` |
| `complexity`, `max-depth`, `max-params` | Small methods; an options object beyond 4 parameters |
| Error handling | Causes preserved, only `Error` objects thrown, promises awaited inside `try`, no `process.exit` |
| Output and environment | No `console`; `process.env` only in entry files; no shell strings |
| `import-x/*`, `unicorn/filename-case` | Import order, named exports only, `node:` prefix, kebab-case files |
| `jsdoc/*` | A purpose comment per file; an informative comment on every class, method, interface, and type alias |
| `eslint-comments`, `reportUnusedDisableDirectives` | Every suppression names one rule and a reason, and is still needed |
| `vitest/*` | No focused, skipped, or conditional tests; strict equality |

Do not add ignores for hand-written code. Turn off a rule that genuinely does not fit for that rule only, with a comment giving the reason; per line, use `// eslint-disable-next-line <rule> -- <reason>`. typescript-eslint can change the strict sets in minor releases, so read its release notes when upgrading.

## vitest.config.ts

[Unit, end-to-end, and performance projects](../assets/common/vitest.config.ts) with the coverage floor. `src/main.ts` is the only coverage exclusion: it only wires objects, and the end-to-end suite runs it. Add an `integration` project, like `e2e`, when tests need containers. It loads [tests/setup.ts](../assets/common/tests/setup.ts), which restores real timers because no Vitest option does.

## .dependency-cruiser.mjs

[The rules](../assets/common/dot-dependency-cruiser.mjs) match any number of features, so a new feature folder needs no change. `cli/`, `api/`, `worker/`, and `ui/` are the delivery shells; add yours to both patterns if it has another name. For the flat stage, replace the feature rules with one that keeps the domain files from importing the adapter and shell files.

## knip.json

[Entry points](../assets/cli/knip.json) knip cannot derive from `package.json` scripts and `bin`. A browser app needs no file.

## stryker.config.json

[The file](../assets/common/stryker.config.json) names the runner in `plugins`, because pnpm's strict `node_modules` hides it from Stryker's plugin discovery.

## Ignore and Editor Files

- [.gitignore](../assets/common/dot-gitignore): only the patterns these tools need. Follow any standards the user has for the structure of `.gitignore` files, and merge into an existing one.
- [.prettierignore](../assets/common/dot-prettierignore): Prettier also skips everything in `.gitignore`. Use its defaults, and add no `.prettierrc`.
- [.gitattributes](../assets/common/dot-gitattributes): keeps LF endings on Windows, where `prettier --check` otherwise fails on a CRLF checkout.
- [.editorconfig](../assets/common/dot-editorconfig): the same endings and indentation in editors.

## pnpm-workspace.yaml

Needed only for several packages ([profiles.md](profiles.md#workspaces)) or when a dependency has a build script. pnpm does not run those by default and pnpm 12 fails the install until each is reviewed: `false` when the package works without it, `true` only for a justified native build.

```yaml
allowBuilds:
  <package>: false
```
