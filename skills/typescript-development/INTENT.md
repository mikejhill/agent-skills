# Intent

Maintain TypeScript engineering guidance with semantic parity to `python-development`, adapted to TypeScript's ecosystem. Keep the entry point short and put conditional detail in focused references.

## Goals

1. Parity with `python-development`: each Python concept has a TypeScript adaptation (table below), at the same level of decisiveness: one predefined toolset, a concrete layout, and enforced rules.
2. New work gets strict, reproducible defaults; existing repositories keep their working tooling and supported consumers.
3. Every template and example is verified in an isolated fixture before it ships.
4. Generic principles come from the user's language-agnostic standards (repository baseline, architecture, documentation, test design) when they exist; this skill supplies the TypeScript tools and mappings and stays complete on its own.

| Python concept | TypeScript adaptation |
| --- | --- |
| uv for runtime, environment, lock | `.node-version` + pnpm (`packageManager`, `devEngines`, frozen lockfile, `allowBuilds`) |
| ruff lint + format | Typed ESLint (`strictTypeChecked`, `stylisticTypeChecked`, jsdoc, vitest plugins) + Prettier |
| Strict ty | Strict `tsc` with every extra strictness option and `erasableSyntaxOnly` |
| poe tasks, `poe check` / `poe fix` | package.json scripts, `pnpm check` / `pnpm fix` |
| import-linter contracts | dependency-cruiser rules |
| pytest + coverage floor | Vitest + v8 coverage thresholds (90%) |
| mutmut | StrykerJS with the Vitest runner |
| `src/<package>/` layout and module list | `src/` with `index.ts`, `main.ts`, and `core/`, `adapters/`, `cli/` growth stages |
| Class-based modules, classmethod entry point | Classes for state and orchestration, pure functions for stateless parsing, `main.ts` composition root |
| Typed dataclasses at boundaries | Decode `unknown` into readonly types; discriminated unions |
| File, class, method docstrings | `@file` comments and TSDoc, presence enforced by eslint-plugin-jsdoc |
| `AppError` hierarchy, stdout/stderr split | `AppError` with `cause`, injected writers, no `console` |
| PEP 723 Script mode | `scripts/<name>.ts` run by Node type stripping, checked by the project config |

## Requirements

- Predefined toolset for new projects: Node Active LTS pinned in `.node-version`, pnpm, TypeScript (newest version typescript-eslint supports), ESLint flat config with typescript-eslint, eslint-plugin-jsdoc and @vitest/eslint-plugin, Prettier, Vitest with v8 coverage, dependency-cruiser, StrykerJS, tsx for development only. Vite for browser builds.
- Existing repositories keep a working package manager, linter (including Biome), runner, and module format unless a migration is agreed.
- Layout and package structure are concrete: `src/`, mirrored `tests/`, `scripts/`, growth stages from flat to layered to feature folders, enforced by dependency-cruiser.
- Strict lint and type checks are enforced by configuration, not instruction: return types, naming, complexity, nesting depth, documentation presence, no console, no enums, no any.
- Coverage floor fails `pnpm test`; mutation testing runs asynchronously and never gates a PR.
- Prefer Node ESM; preserve or deliberately test CommonJS or dual output.
- Do not name other skills; refer to repository-baseline, architecture, documentation, and test-design standards by capability.
- Validate templates only inside isolated fixtures: no global installs, credentials, network-policy changes, or real-project changes.

## Preservation

Original seven-file TypeScript skill captured in canonical Git commit `86382d6` before editing. Python skill and shared configuration are read-only inputs to this work. Generated harness copies are updated only by the coordinated scoped SkillSinc distribution.

## Validation record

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
