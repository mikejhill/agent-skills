# Intent

Maintain TypeScript engineering guidance with semantic parity to `python-development`, adapted to TypeScript's ecosystem. Keep the entry point short and put conditional detail in focused references.

## Goals

1. Parity with `python-development`: each Python concept has a TypeScript adaptation (table below), at the same level of decisiveness: one predefined toolset, a concrete layout, the same class-first stance, and enforced rules.
2. New work gets strict, reproducible defaults; existing repositories keep their working tooling and supported consumers.
3. Every template and example is verified in an isolated fixture before it ships.
4. Generic principles come from the user's language-agnostic standards (repository baseline, architecture, documentation, test design) when they exist; this skill supplies the TypeScript tools and mappings and stays complete on its own.

| Python concept | TypeScript adaptation |
| --- | --- |
| uv for runtime, environment, lock | `.node-version` + pnpm (`packageManager`, `devEngines`, frozen lockfile, `allowBuilds`) |
| ruff lint + format | Typed ESLint (`strictTypeChecked`, `stylisticTypeChecked`, import-x, unicorn, jsdoc, eslint-comments, vitest plugins) + Prettier |
| Strict ty | Strict `tsc` with every extra strictness option and `erasableSyntaxOnly` |
| poe tasks, `poe check` / `poe fix` | package.json scripts, `pnpm check` / `pnpm fix` |
| import-linter contracts | dependency-cruiser rules |
| pytest + coverage floor | Vitest + v8 coverage thresholds (90%) |
| mutmut | StrykerJS with the Vitest runner |
| `src/<package>/` layout and module list | `src/` with `index.ts`, `main.ts`, feature folders, and a `cli/`, `api/`, `worker/`, or `ui/` shell |
| Class-based modules, no module-level functions, classmethod entry point | The same, enforced by `no-restricted-syntax`; static methods for stateless behavior; `Main.run` in `main.ts` |
| Typed dataclasses at boundaries | Decode `unknown` into readonly types; discriminated unions |
| File, class, method docstrings | `@file` comments and TSDoc, presence enforced by eslint-plugin-jsdoc |
| `AppError` hierarchy, `logging` to stderr, stdout for output | `AppError` with `cause`, injected writers, a `Logger` port filled by pino, no `console` |
| PEP 723 Script mode | `scripts/<name>.ts` run by Node type stripping, checked by the project config |

## Requirements

- "The skill should prescribe specific language toolset, including build tools, build patterns, dependency management, linters, linter rules, type-checking tools and rules, import rules and patterns, auto-formatters, task runners, standard test frameworks and coverage tools (including for unit, integration, e2e, performance, UX, and mutation tests, along with any others), verification patterns, and templates for files such as these, GitIgnore, and more."
- Node Active LTS pinned in `.node-version`, pnpm, the newest TypeScript version typescript-eslint supports, ESLint flat config with typescript-eslint, eslint-plugin-jsdoc and @vitest/eslint-plugin, Prettier, Vitest with v8 coverage, dependency-cruiser, and StrykerJS. Vite for browser builds.
- Existing repositories keep a working package manager, linter (including Biome), runner, and module format unless a migration is agreed.
- "OOP and class-driven development should be strongly preferred. Top-level functions and other statements should be avoided."
- "Strict linting should be strongly enforced in all locations, including types, error-handling, and other rules."
- "The skill should define code standards for file headers, line comments, docstrings, error-handling, and logging."
- "The skill should describe standard patterns for different modes, similar to those in the python-development skill. This should support different types of solutions, including one-offs, scripts, CLIs, libraries, services, and more."
- "The skill should complement and minimize overlap with our other skills, such as test-design and software-architecture."
- Comply with the user's standards for writing skills.
- Layout and package structure are concrete: `src/`, mirrored `tests/`, `scripts/`, growth stages from flat to layered to feature folders, enforced by dependency-cruiser.
- Strict lint and type checks are enforced by configuration, not instruction: class-first structure, return types, naming, complexity, nesting depth, documentation presence, no console, no enums, no any.
- Coverage floor fails `pnpm test`; mutation testing runs asynchronously and never gates a PR.
- Prefer Node ESM; preserve or deliberately test CommonJS or dual output.
- Do not name other skills; refer to repository-baseline, architecture, documentation, and test-design standards by capability.
- Validate templates only inside isolated fixtures: no global installs, credentials, network-policy changes, or real-project changes.

## Preservation

Original seven-file TypeScript skill captured in canonical Git commit `86382d6` before editing. Python skill and shared configuration are read-only inputs to this work. Generated harness copies are updated only by the coordinated scoped SkillSinc distribution.

## Validation record

2026-12-24 fixtures (Linux, Node 26.15.1, pnpm 12.30.1): TypeScript 6.0.3 (typescript-eslint 8.77.0 still requires `<6.1.0`; TypeScript 7.1.2 is current), typescript-eslint 8.76.0, ESLint 10.17.0, import-x 4.20.4, unicorn 81.0.2, jsdoc 65.9.2, eslint-comments 4.8.1, Vitest 5.1.2, knip 6.57.0, dependency-cruiser 18.9.1, StrykerJS 10.2.0, publint 0.3.25, attw 0.18.6, fast-check 5.0.1, Fastify 5.12.10, pino 10.4.0, Zod 4.6.7, autocannon 9.0.0, Vite 8.4.5, Playwright 1.66.1, axe 4.14.1.

- The files in `assets/` and `references/examples.md` come from passing projects, and each project was rebuilt from `assets/` by following project-setup.md. CLI and library, and service: `pnpm verify` passed. Browser app: `pnpm check` passed, and Playwright with axe passed in light and dark themes on a preinstalled Chromium.
- Also run: the packed CLI installed in a separate project and type-checked with `skipLibCheck` off, the performance budget passing and failing, the load budget, a Stryker run (90%), a Vite SSR bundle of the service started from an empty folder, and one with a dynamic import that stays in one file, a library-only project and a scripts-only project, a CommonJS build of the CLI, the React override on one component, and the standalone script check.
- Probes confirmed that lint rejects a top-level function, a function constant, module `let`, import-time statements, `await`, and calls in module constants, a second start statement, `private`, `process.env`, `exec`, a swallowed cause, an undescribed suppression, and a focused test, and that dependency-cruiser rejects I/O in `core/`.
- Not exercised: Windows and macOS, Testcontainers, MSW, the worker target, and a pnpm workspace beyond install, recursive build, and root lint.

2026-12-18 fixture (Linux, Node 26.15.1, pnpm 12.29.0): TypeScript 6.0.3 (typescript-eslint 8.76.0 still requires `<6.1.0`; TypeScript 7.1 is current), ESLint 10.17.0, @eslint/js 10.0.1, eslint-plugin-jsdoc 65.8.5, @vitest/eslint-plugin 1.6.28, Prettier 3.10.3, Vitest and @vitest/coverage-v8 5.1.2, dependency-cruiser 18.9.1, tsx 4.23.16, StrykerJS 10.1.1, @types/node 24.19.5. Every config in project-setup.md and every file in templates.md and examples.md passed `pnpm check` (format, lint, types, boundaries, tests with coverage, build); negative probes confirmed lint, `erasableSyntaxOnly`, and dependency-cruiser failures; the built bin, a packed tarball installed in a separate project, Node type stripping of a script, and a Stryker run were exercised. Not exercised: Windows and macOS, the browser, workspace, and CommonJS profiles.

Earlier record:

Baseline environment: Windows, Node 24.7.0. TypeScript is pinned to 6.0.3 because typescript-eslint 8.72.1 requires `>=4.8.4 <6.1.0`. Tools are installed only inside isolated fixtures with install scripts disabled; no global installation, credentials, network-policy changes, or real-project mutation.

- Skill frontmatter/schema and all relative reference links checked.
- Exact compiler/lint templates and complete source examples exercised in an isolated package: strict source/test typecheck, typed lint, formatter check, behavior tests, declaration build and emitted ESM loading.
- Independent forward tests cover an npm/CommonJS library, a compiled Node ESM CLI/service, and a two-package pnpm workspace; detailed outcomes and remaining platform limits are recorded in the task's validation report.
- Browser/framework, dual-output packaging, native type stripping, other OSes and additional supported runtimes are criteria-based profiles, not certified complete templates.

Consult current primary documentation linked in references before upgrading. Exact tool pins record tested compatibility, not a permanent recommendation to use an old patch.

## Log

- 2026-04-10: Initial Biome/tsx/use-case/CLI profiles and fnm runtime guidance.
- 2026-10-29: Review against actual Python skill; preserve original; add modular boundaries, comprehensive typing/typed lint, runtime/package discipline, compatible module profiles and isolated forward tests. Correct invalid Biome 2 keys, emitted extension examples, unsafe JSON casts and parser side effects.
- 2026-11-22: [agent] Migrated to the `skill-development` standard: Goals and Requirements sections added from the existing content; shorter description; README added. Preservation, validation record, and log entries kept verbatim.
- 2026-11-22: [agent] Restored the TypeScript 6.0.3 pin rationale (typescript-eslint 8.72.1 requires `>=4.8.4 <6.1.0`) to the validation record; it had existed only in a reconstructed log entry.
- 2026-11-22: [agent] Removed named references to other skills and instruction files; adjacent concerns are now described by capability ("any ... standards the user has") so the skill stands alone.
- 2026-12-18: [agent] Operator asked for parity in maturity with the Python skill: "projects should use a predefined set of tools, include guidance for module layouts and package structures, and include strict linting and testing practices. These should also rely on central skills for guiding principles instead when possible, such as project-setup, software-architecture, technical-documentation, and test-design." Rebuilt to the Python skill's shape: decisive toolset, project-setup.md (layout, package structure, all configs), testing.md, cli.md, profiles.md, source templates. Added dependency-cruiser, eslint-plugin-jsdoc, @vitest/eslint-plugin, stylisticTypeChecked, complexity and depth limits, coverage thresholds, Stryker. Dropped node:test as an alternative runner; Biome kept for existing repositories only. CLI exit codes aligned with Python (2 = usage). Verified on Node 26 LTS and pnpm 12.
- 2026-12-18: [operator] "Is ESLint the correct solution? If it is, then yes, retain version compatibility across TS, the linter, and any other necessary solutions. Ensure all included components are modern, highly robust, and include very large communities with very strong community support." Kept ESLint + typescript-eslint: largest community (~230M weekly downloads vs Oxlint ~61M, Biome ~33M) and the only complete type-aware strict rule sets plus stable jsdoc/naming plugins. Oxlint type-aware (stable July 2026, TypeScript 7, 59/61 type-aware rules) lacks naming-convention and require-jsdoc, and its ESLint-plugin support is alpha; revisit if typescript-eslint's TypeScript 7 support stalls. Rule: stay on TypeScript 6.0.x until typescript-eslint's peer range includes 7, then upgrade together; never run two compilers. Package layout, quality-gate policy, and required test gates now come from the user's general standards.
- 2026-12-18: [operator] Feature-first layout (see the architecture standards). Templates restructured to `src/stats/{index.ts,core/,adapters/}`, `src/cli/` shell, `src/shared/`; dependency-cruiser rules generalized to any number of features (core independence, public-surface-only imports, isolated adapters, `shared/` leaf), verified with negative probes.
- 2026-12-18: [agent] Codex gpt-6.2-sol strict-config evals left out coverage thresholds and the dependency-cruiser gate. SKILL.md now lists what `pnpm check` runs, including the 90% coverage thresholds and `depcruise`.
- 2026-12-24: Class-first design, strict lint everywhere, a prescribed tool per slot and suite, code standards, and patterns per solution type; requirements above quote the request. This reverses the 2026-12-18 choice of plain functions for stateless parsing.
- 2026-12-24: [agent] Class-first is enforced by `no-restricted-syntax`, which rejects top-level functions, function constants, module state, and import-time work; `no-extraneous-class` allows static-only classes. Exceptions: inline callbacks, framework components and hooks, and function exports an API requires.
- 2026-12-24: [agent] Added import-x, selected unicorn rules, eslint-comments, knip, publint, and attw. unicorn's rules are selected one by one because its recommended set conflicts with class-first code (`no-static-only-class`). Source imports use `.ts` with `rewriteRelativeImportExtensions`, so Node runs source and scripts directly and tsx is gone. `fix` lints before formatting, because lint fixes can leave unformatted code.
- 2026-12-24: [agent] Fastify, Zod, and pino are the service defaults; NestJS needs decorators, which Node type stripping cannot run. Existing repositories keep their structure, functions included, as the Python standard says.
- 2026-12-24: Must comply with the user's skill-writing standards.
- 2026-12-24: [agent] For that, project files moved from code blocks in references to `assets/` as whole projects (`common/` plus one target), so an agent copies them instead of reading and retyping them. Files whose real name starts with a dot are stored as `dot-<name>`: SkillSinc 0.15.0 does not deliver dotfiles. Generic test-design rules, the trade-offs list, and lists of rules the linter already enforces were cut.
- 2026-12-24: [agent] tsx left the required toolset because Node now runs the source. `strict-boolean-expressions` rejects every non-boolean condition, so the explicit-comparison rule is enforced instead of written down.
- 2026-12-24: [agent] Added `scripts/new_project.py`. In the first eval run, agents read every asset before writing it, which cost Codex 69% more tokens, and one run left out the dependency-cruiser file. The script copies, renames, and trims the files per target, and `EDITS` fails loudly when an edited asset no longer matches. It never merges into an existing `package.json`: a safe merge needs judgment about `type`, `exports`, and pins, so it prints the generated one instead.
- 2026-12-25: [agent] Dotfiles in `assets/` have their real names again, reversing the 2026-12-24 `dot-<name>` choice: SkillSinc 0.17.0 delivers them. If an install drops them anyway, the script fails because `.gitignore` is missing.
