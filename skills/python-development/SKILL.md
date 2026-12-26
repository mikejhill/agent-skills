---
name: python-development
description: >-
  Python standards for snippets, scripts, and packaged projects: uv, ruff, ty,
  poe, pytest, src layout, and class-based design. Use when writing,
  refactoring, or reviewing Python, or when configuring a Python project, its
  dependencies, packaging, build backend, or sdists and wheels for PyPI.
---

# Python Development

Produce Python in one of three modes. This file holds the rules that always apply; load the references only when the task needs them.

## Modes

| Mode | Use when | Output |
| --- | --- | --- |
| **OneOff** | Snippet, REPL expression, quick inline answer | 1–5 lines (max 10), no file |
| **Script** | Single reusable file, no package needed | One `.py` file with PEP 723 inline metadata, run with `uv run` |
| **FullProject** | Package, reusable tool, CLI, or multi-file code | `src/<package>/` project managed by uv |

Default to **FullProject** when ambiguous. Details and guardrails: [references/modes.md](references/modes.md).

**Existing repositories:** read `pyproject.toml`, the lockfile, the Python pin, and the lint, type, and test configuration first. Keep a working package manager, build backend, linter, type checker, and test runner, and match the surrounding code's structure, functions included; a narrow edit does not authorize a toolchain migration or a refactor to classes. The rules below then apply only where they fit what is there. Propose a migration separately with its impact.

## Core Rules (Script and FullProject)

**Toolchain**

- uv for Python versions, environments, dependencies, locking, and running (`uv add`, `uv sync`, `uv run`). In a new project, never `pip`, `venv`, `poetry`, `Pipfile`, or `requirements.txt`; uv creates and syncs the environment, never by hand.
- Global command-line tools install with `uv tool install`, not into a project or the system Python.
- `uv_build>=0.14.0` as the build backend; earlier releases can write sdists that PyPI rejects, and raising the bound fixes that without changing backends.
- ruff for linting and formatting; ty for type checking with **every rule set to error** (`[tool.ty.rules] all = "error"`).
- import-linter for architecture contracts (`uv run poe boundaries`).
- poe (`poethepoet`) for project tasks: `uv run poe check` must pass before delivery.
- All tool config lives in `pyproject.toml`; no separate config files.

**Layout**

- All FullProject source code lives in `src/<package>/` — no flat layouts, no `main.py` at the root.
- Tests live in `tests/`, mirroring the source modules.
- Divide by feature, never by technical role: flat modules for one feature, then `<feature>/` subpackages that export their public names from `__init__.py`, then `core/` and `adapters/` inside a feature that grows, following any architecture standards the user has, as in [project-setup.md](references/project-setup.md#package-structure). import-linter enforces the direction.

**Design**

- Prefer classes strongly. Put behaviour in methods; avoid module-level functions.
- The only accepted module-level functions are pytest fixtures in `conftest.py`. Entry points are classmethods (`package.__main__:Application.main`).
- `@dataclass(frozen=True, slots=True)` for configuration and value objects; regular classes for stateful services.
- No module-level mutable state; module level holds only imports, constants, `logger`, and class definitions.
- Guard clauses at method entry; max 3 levels of nesting.

**Typing**

- Annotate every parameter and return type; `from __future__ import annotations` in every module.
- No `Any`, no bare `# type: ignore`, no unexplained `cast()`.
- Convert untyped boundaries (argparse `Namespace`, JSON, env vars) to typed dataclasses immediately.

**Documentation and comments**

- Every file starts with a docstring stating what the file is for.
- Every class, method, and function has a docstring — one line by default; add Google-style `Args:`/`Returns:`/`Raises:` only when they say something the signature doesn't.
- Use short comments as logical headers for blocks of code (`# Validate inputs`, `# Build report`).
- No inline commentary on obvious code. Inline comments only for niche behaviour, workarounds, or surprising exceptions.

**Errors and output**

- Specific exceptions only; custom hierarchy rooted at `AppError` in `exceptions.py`; chain with `raise ... from err`.
- Never bare `except:` or silent suppression.
- Diagnostics go through `logging` (stderr); program output goes to stdout via `sys.stdout.write`. No `print()` outside OneOff.

## Procedure

1. Pick the mode ([modes.md](references/modes.md)); for an existing repository, read its toolchain first.
2. **New FullProject:** run the bundled script; there is no need to read it or the files it copies. `<skill-dir>` is the folder that holds this file.

   ```bash
   python3 "<skill-dir>/scripts/new_project.py" <folder> --name <project-name>   # Windows: py -3
   ```

   - It writes `pyproject.toml` with every tool configured, `.gitignore`, `.python-version`, `README.md`, and a sample CLI with tests, and never changes an existing file. The package is the name with underscores.
   - It prints JSON: `written`, and `kept` for existing files it left alone.
   - Then replace the sample and run `uv sync`, as [project-setup.md](references/project-setup.md#bootstrap) lists; it also covers libraries and writing the files without a shell or Python.
   - In a project with a working toolchain, run it only if the user asked to replace that.
3. **Script:** create the file with `uv init --script <file>.py` and add dependencies with `uv add --script <file>.py <dep>`.
4. Write code following [code-standards.md](references/code-standards.md).
5. Write tests following [testing.md](references/testing.md).
6. Verify: `uv run poe fix` then `uv run poe check` (FullProject), the script commands in [modes.md](references/modes.md), or an existing repository's own checks. Fix every finding before delivering; never weaken tool config to make it pass.

## References

| Read | When |
| --- | --- |
| [references/modes.md](references/modes.md) | Choosing a mode; writing a OneOff or a PEP 723 script |
| [references/project-setup.md](references/project-setup.md) | Choosing a layout or package structure, building a library, writing a project without the script, or changing the build, dependencies, or a tool's configuration |
| [references/code-standards.md](references/code-standards.md) | Writing or reviewing code: OOP rules, docstrings, comments, typing, errors, logging, naming |
| [references/cli.md](references/cli.md) | Building a command-line interface or entry point |
| [references/testing.md](references/testing.md) | Writing or reviewing tests, fixtures, coverage, suites beyond unit tests |
| [references/examples.md](references/examples.md) | Worked OneOff, Script, and procedural-to-OOP refactor examples |

## Scope

**In scope:** Python scripts, CLI tools, libraries, and automation; refactors; packaging; testing.

**Owned elsewhere:** repository baseline (root files, `docs/` tree, CI, releases), quality-gate policy, language-agnostic architecture and package layout, documentation style, and test design and required test gates follow any standards the user has for those subjects. This skill supplies the Python tools and mappings for them and stands alone when none exist.

**Out of scope unless requested:** web frameworks (Django, Flask, FastAPI), notebooks, ML pipelines, GUIs, C extensions, Docker or deployment. Async code is in scope only when the task needs concurrency.

User requirements override these defaults unless they break a core rule above; when they do, say so and ask.

## Trade-offs

When ambiguous, choose the left side:

- Maintainability over brevity
- Explicit types over inference
- Classes over procedural convenience
- Tooling-enforced rules over instruction-only rules
- Failing loudly over guessing
