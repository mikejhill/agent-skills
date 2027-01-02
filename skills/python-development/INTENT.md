# Intent

Codify Python development standards — from one-off snippets to packaged CLI tools and libraries — on the Astral toolchain.

## Goals

1. Every rule enforceable by tooling or verifiable by inspection
2. Three modes: OneOff (inline), Script (single-file PEP 723), FullProject (packaged)
3. Astral toolchain: uv for environments and packaging, ruff for linting and formatting, ty for strict type checking; poe for task running
4. Strongly class-based design: behaviour in methods, module-level functions only where a tool requires them
5. Every file, class, and method documented concisely; comments as short logical headers, not inline narration
6. Templates are copy-paste ready and pass `uv run poe check` unmodified
7. Progressive discovery: SKILL.md holds the always-on rules; topic references load on demand

## Requirements

- Three modes: OneOff (inline), Script (single-file PEP 723 run with `uv run`), FullProject (packaged, `src/<package>/`).
- Toolchain: uv for Python versions, environments, dependencies, locking, and running; ruff for linting and formatting; ty with every rule set to error; poe for tasks. No pip, venv, poetry, or `requirements.txt`; never a hand-made virtual environment. Global CLIs via `uv tool install`. All tool config in `pyproject.toml`.
- Strongly class-based: behaviour in methods; module-level functions only where a tool requires them (pytest fixtures); entry points are classmethods.
- Every file, class, and method has a concise docstring. Comments are short logical headers, not inline narration.
- Strict typing: annotate everything, no `Any`, no bare `type: ignore`; convert untyped boundaries to typed dataclasses.
- Specific exceptions under one `AppError` hierarchy; logging to stderr, program output to stdout.
- pytest tests with a coverage gate; `uv run poe check` passes before delivery.
- Package structure guidance (flat, layered `core/`/`adapters/`/`cli/`, feature subpackages) enforced by import-linter contracts in `pyproject.toml`.
- A named tool per test suite (Hypothesis, Playwright, mutmut, pip-audit) so projects don't improvise.
- Generic principles (repository baseline, architecture, documentation, test design) come from the user's language-agnostic standards when they exist, referred to by capability; the skill stays complete on its own.
- Templates are copy-paste ready and pass `uv run poe check` unmodified.

## Log

- 2026-03-15: Created skill targeting Python CLI tools and automation scripts
- 2026-04-03: Standardized toolchain on uv, Ruff, and ty replacing pip,
  flake8, and mypy
- 2026-04-03: Refined via tribunal (2 iterations, severity 78 → 25) — added
  FA rule, error handling patterns, reduced standards.md duplication
- 2026-04-03 [agent]: Fixed constructor mismatch between SKILL.md example and
  templates.md; added exceptions.py to refactor example; added Namespace typing
  guidance
- 2026-10-02 [agent]: Renamed python-scripting → python-development. Added
  Script mode (PEP 723), poe tasks, strict ty (`all = "error"`), expanded ruff
  rule set, `uv_build` backend, classmethod entry points (no top-level
  functions), file/class/method docstring and comment rules, full repository
  layout (`scripts/`, `docs/`, root docs), coverage gate. Split standards.md
  into project-setup, code-standards, cli, and testing references for
  progressive discovery. Templates verified with ruff 0.16.10, ty 0.0.84,
  uv 0.11.32
- 2026-11-22: [agent] Migrated to the `skill-development` standard: shorter description, README added, and a Requirements section reconstructed from the goals and log above. No rule changes.
- 2026-11-28: [agent] Absorbed the last two rules of the removed path-scoped Python setup instruction (hand-made venvs forbidden, `uv tool install` for global CLIs). Operator: the instruction's path conditions were flaky across harnesses and its content isn't needed on every prompt; this skill already covered the rest.
- 2026-11-28: [agent] Codex review: description now also triggers on Python project setup and configuration; `Pipfile` added to the forbidden files.
- 2026-12-18: [agent] Operator asked that Python and TypeScript project definitions share one maturity level: "projects should use a predefined set of tools, include guidance for module layouts and package structures, and include strict linting and testing practices. These should also rely on central skills for guiding principles instead when possible, such as project-setup, software-architecture, technical-documentation, and test-design." Added Package Structure (growth stages), import-linter contracts and the `boundaries` poe task (templates verified with import-linter 2.18), a tools-by-suite table, suites beyond unit tests, and deferral of root files, docs, and test design to the user's general standards.
- 2026-12-18: [operator] Package layout, quality gates, and required test gates moved to the general architecture, project-setup, and test-design standards; this skill keeps the Python mapping (stage trees, import-linter contracts, tool config).
- 2026-12-18: [operator] Feature-first layout. Package Structure stages rewritten; import-linter example uses `layers` with `containers` per feature plus public-surface `forbidden` contracts with `allow_indirect_imports`, verified with import-linter 2.18.
- 2026-12-20: [operator] PyPI flagged a GNU-format sdist built with `uv_build` 0.11. Stay on `uv_build` (other backends would add a second toolchain) and require a lower bound of at least 0.14.0. Measured by building one project with `uv_build` 0.11.33, 0.12.0, 0.12.24 (GNU headers) and 0.13.0, 0.13.17, 0.14.0 (pax); 0.14 rather than 0.13 because 0.13 still lets an environment variable restore the GNU writer (astral-sh/uv#23989), and because the installed uv's built-in backend is used whenever it falls in the range. Template pin moved to `>=0.14.0,<0.15.0`; the boundaries-outcome fixture follows it.
- 2026-12-20: [agent] Description now names packaging and build backends: in evals, a prompt about PyPI rejecting an sdist loaded the skill in 1 of 3 Claude runs, and without it the agent switched backends.
- 2026-12-21: [operator] "Essentially, all skills within the repository should be reviewed and refined." Added the existing-repositories rule the TypeScript and Java standards already had: without it, a small edit in a Poetry or function-based project read as a reason to migrate it. The `[tool.*]` configuration was copied in both `templates.md` and `project-setup.md`; it now lives only in `project-setup.md`. Feature packages export what the composition root constructs, because the import contract blocks it from reaching `adapters`. Description cut to under 300 characters. The `uv_build` floor moved into `SKILL.md`, because one of three eval runs never opened the reference and switched to Hatchling. The assembled template passes `uv run poe check` with uv 0.14.0, ruff 0.17.8, ty 1.5.0, and import-linter 2.18.
- 2026-12-25: Move the templates into `assets/`, because the user's skill-writing standards require it.
- 2026-12-25: [agent] `templates.md` and the configuration blocks of `project-setup.md` became one runnable project in `assets/project/`. `scripts/new_project.py` copies it under the project's name, so an agent neither reads nor retypes the files; the TypeScript standard gained from the same design. It replaces `uv init`, whose generated `main()` and missing configuration had to be corrected by hand. The project passes `uv run poe check` with ruff 0.17.8, ty 1.5.0, and import-linter 2.18.
- 2027-01-02: [agent] Added the mutmut section to `testing.md` after a project's mutation run failed for seven weeks while CI passed. The causes were paths missing from `also_copy` and three tests that failed on the second run in one process, none of which the skill mentioned. Rejected: running the suite twice in `poe check`, which doubles its time to find what the weekly run and its alert issue already report. Eval case `mutmut-second-run-outcome` added.
