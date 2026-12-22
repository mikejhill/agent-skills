# Project Setup

How to create and configure a FullProject: uv, repository layout, package structure, `pyproject.toml`, ruff, strict ty, import-linter, poe tasks, and verification.

## Bootstrap

```bash
uv init --package --build-backend uv --python 3.12 <project-name>
cd <project-name>
uv add --dev ruff ty pytest pytest-cov pytest-randomly poethepoet import-linter
uv add <runtime-dependency>          # Runtime dependencies, as needed
```

Then:

1. Replace the generated `src/<package>/__init__.py` (it contains a `main()` function) with the template in [templates.md](templates.md).
2. Point `[project.scripts]` at the class entry point: `<project-name> = "<package>.__main__:Application.main"`.
3. Add the `[tool.ruff]`, `[tool.ty]`, `[tool.pytest]`, `[tool.coverage]`, `[tool.importlinter]`, and `[tool.poe]` sections below.
4. Create the remaining directories from the layout as they become needed — don't add empty ones.
5. Run `uv sync`, then `uv run poe fix` and `uv run poe check`.

Keep the `[build-system]` block that `uv init` writes; it pins `uv_build` to the installed uv's version range. That range's lower bound must be at least `0.14.0`: releases before 0.13 write sdists with GNU tar headers, 0.13 can still switch back to that writer through an environment variable, and [PyPI is moving to reject anything but POSIX pax sdists](https://blog.pypi.org/posts/2026-11-18-stricter-checks-for-uploaded-sdists/). The bound matters even when CI passes: `uv build` uses its own built-in backend whenever the installed uv falls inside the range, so a wide range builds GNU sdists on a machine with an older uv. If it is lower, run `uv self update` and regenerate the range, or replace both bounds with the current release series (for example `uv_build>=0.14.0,<0.15.0`); raising only the lower bound can leave an unsatisfiable range. Fix existing projects the same way, then confirm with `uv build --sdist` that the archive is pax.

## Repository Layout

```text
project-name/
├── .github/                    # CI workflows, issue/PR templates
├── .gitignore
├── .python-version             # Python version pin read by uv (e.g. 3.12)
├── pyproject.toml              # Metadata, dependencies, and ALL tool config
├── uv.lock                     # Always committed
├── README.md                   # Root files and docs/ follow the repository's baseline
├── .env.example                # Documented env vars; real .env is gitignored
├── src/
│   └── package_name/           # Importable package — ALL source code lives here
│       ├── __init__.py
│       ├── __main__.py         # Application entry point class
│       ├── py.typed            # PEP 561 marker (libraries)
│       ├── cli.py              # Argument parsing
│       ├── config.py           # Typed settings dataclasses
│       ├── core.py             # Primary business logic
│       ├── models.py           # Dataclasses and enums
│       ├── exceptions.py       # Exception hierarchy
│       └── subpackage/         # Group related modules as the package grows
│           └── __init__.py
├── tests/
│   ├── conftest.py             # Shared fixtures
│   ├── fixtures/               # Static test data files
│   ├── test_core.py            # Mirrors src/package_name/core.py
│   └── subpackage/             # Mirrors src/package_name/subpackage/
├── docs/                       # Documentation beyond the root README
├── scripts/                    # Dev/ops helper scripts not shipped in the package
├── examples/                   # Runnable usage examples (libraries)
├── data/                       # Sample or reference data used at runtime or in dev
└── .venv/                      # Managed by uv; gitignored
```

### Placement Rules

| Asset | Location |
| --- | --- |
| Importable code | `src/<package>/` — never at the repo root, never in `scripts/` |
| Additional top-level packages | Siblings under `src/`, each with `__init__.py` |
| Package data read at runtime (templates, default config) | Inside `src/<package>/` (e.g. `src/<package>/resources/`), loaded with `importlib.resources` |
| Tests | `tests/`, mirroring the `src/<package>/` tree |
| Test data files | `tests/fixtures/` |
| Helper scripts (release, data refresh, codegen, one-off maintenance) | `scripts/`, as PEP 723 scripts (see [modes.md](modes.md)); expose frequently used ones as poe tasks |
| Shell or PowerShell helpers | `scripts/` |
| Root files (README, LICENSE, CHANGELOG, CONTRIBUTING, SECURITY, AGENTS.md), `docs/`, CI | Follow any repository-baseline and documentation standards the user has; otherwise conventional root files at the root, everything else in `docs/`, workflows in `.github/workflows/` |
| Local secrets | `.env` (gitignored); document variables in `.env.example` |
| Build output, caches, venvs | Never committed (`dist/`, `.venv/`, `.ruff_cache/`, `.pytest_cache/`, `.coverage`) |

Do NOT create `main.py`, `setup.py`, `setup.cfg`, `requirements*.txt`, `Pipfile`, `tox.ini`, `.flake8`, `mypy.ini`, `ruff.toml`, or `pytest.ini`. Everything those files did lives in `pyproject.toml`.

## Package Structure

Divide by feature, never by technical role at the top level; the stages and the dependency rule follow any architecture standards the user has. This is how they look in Python. Size the structure to the code; never create empty packages.

| Stage | Shape |
| --- | --- |
| Flat (one feature, a few modules) | Modules in `src/<package>/`, one per responsibility: `models.py`, `exceptions.py`, `config.py`, `core.py`, `cli.py`, `__main__.py` (the [templates](templates.md)) |
| Features (a second capability, or ~10 modules) | `src/<package>/<feature>/` subpackages whose `__init__.py` exports the feature's public names, plus `cli/` (or `gui/`, `api/`) as the delivery shell, `shared/`, and `__main__.py` as the composition root |
| Layers inside features (a feature with several adapters or ~10 modules) | That feature gets `core/` (domain values, use cases, `Protocol` ports) and `adapters/` subpackages |
| Units | A feature becomes a uv workspace member when build time or reuse needs it |

- Never add top-level `controllers/`, `services/`, `repositories/`, or `models/` packages.
- Inside a feature, dependencies point inward: `core` imports only its own `core`, `shared`, and the standard library (no I/O modules). Adapters implement core `Protocol`s. Only `__main__.py` constructs concrete adapters.
- Other features, the delivery shell, and `__main__.py` import a feature only through its package (`from package_name.billing import Invoice`), never its submodules. Its `__init__.py` therefore also exports the adapters, or one factory that builds the feature, for `__main__.py` to construct. `shared` imports no feature.
- Modules are named for one responsibility (`stats_service.py`, `file_text_source.py`); no `utils.py`, `helpers.py`, or `common.py`.
- import-linter checks these rules on every `uv run poe check`; add each new feature to the contracts.

## pyproject.toml

### Metadata and dependencies

```toml
[project]
name = "package-name"
version = "0.1.0"
description = "Short description of the project."
readme = "README.md"
requires-python = ">=3.12"
dependencies = []

[project.scripts]
package-name = "package_name.__main__:Application.main"

[build-system]
requires = ["uv_build>=0.14.0,<0.15.0"]  # uv init's range; lower bound at least 0.14.0 (pax sdists)
build-backend = "uv_build"

[dependency-groups]
dev = [
    "import-linter>=2.18",
    "poethepoet>=0.48",
    "pytest>=8.4",
    "pytest-cov>=7.0",
    "pytest-randomly>=5.1",
    "ruff>=0.16",
    "ty>=0.0.84",
]
```

Let `uv add` / `uv add --dev` write these entries; it records the current minimum versions. Shown versions are illustrative.

**Dependency rules:**

- Runtime dependencies in `[project] dependencies`; dev tools in `[dependency-groups] dev` (PEP 735).
- Libraries: lower-bound pins (`"httpx>=0.28"`) for compatibility. Applications: rely on `uv.lock` for exact reproducibility.
- Upgrade deliberately: `uv lock --upgrade-package <name>` or `uv lock --upgrade`.
- Python versions are managed by uv (`uv python install`, `.python-version`), not by system installers.

### ruff (lint and format)

```toml
[tool.ruff]
target-version = "py312"
line-length = 88
src = ["src", "tests"]

[tool.ruff.lint]
select = [
    "A",     # flake8-builtins: no shadowing builtins
    "ANN",   # flake8-annotations: every signature annotated, no Any
    "ARG",   # unused arguments
    "B",     # flake8-bugbear
    "BLE",   # no blind except
    "C4",    # comprehensions
    "C90",   # mccabe complexity
    "D",     # pydocstyle: file, class, method docstrings
    "DTZ",   # timezone-aware datetimes
    "E",     # pycodestyle errors
    "ERA",   # no commented-out code
    "F",     # pyflakes
    "FA",    # from __future__ import annotations
    "FBT",   # no boolean positional arguments
    "G",     # logging format strings
    "I",     # isort
    "LOG",   # logging misuse
    "N",     # pep8-naming
    "PERF",  # performance anti-patterns
    "PGH",   # no blanket type: ignore / noqa
    "PIE",   # misc lints
    "PL",    # pylint
    "PT",    # pytest style
    "PTH",   # pathlib over os.path
    "RET",   # return statements
    "RSE",   # raise statements
    "RUF",   # ruff-specific
    "S",     # bandit security
    "SIM",   # simplifications
    "T20",   # no print()
    "TID",   # tidy imports
    "TRY",   # exception handling
    "UP",    # pyupgrade
    "W",     # pycodestyle warnings
]
ignore = [
    "D107",    # __init__ docstring: the class docstring covers it
    "TRY003",  # long messages in raise: context-rich messages are required here
]
# TC excluded: moving annotation-only imports into TYPE_CHECKING blocks hurts readability.

[tool.ruff.lint.per-file-ignores]
"tests/**" = [
    "S101",     # assert is how pytest works
    "PLR2004",  # literal expected values are clearer in tests
]

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"

[tool.ruff.lint.mccabe]
max-complexity = 10

[tool.ruff.format]
docstring-code-format = true
```

Formatting, import order, naming, docstring presence, annotation presence, and `print()` bans are all enforced here — don't restate them as instructions; fix what ruff reports.

### ty (strict type checking)

```toml
[tool.ty.rules]
all = "error"
```

`all = "error"` raises every ty rule to error, including rules that are off by default (e.g. `redundant-condition-strict`). ty reads `requires-python` and the `src/` layout automatically.

Strictness rules:

- Do NOT downgrade rules to make a check pass. If a rule genuinely doesn't fit, override that one rule after `all` with a comment explaining why:

    ```toml
    [tool.ty.rules]
    all = "error"
    some-rule = "warn"  # Reason this rule doesn't apply to this project
    ```

- Suppress a single line only with a rule code and reason: `# ty: ignore[rule-name]  # reason`.
- Combined with ruff `ANN` (incl. `ANN401` banning `Any`) and `PGH` (banning blanket ignores), this is the project's strict typing gate.

### import-linter (architecture boundaries)

Small flat layout (the [templates](templates.md)):

```toml
[tool.importlinter]
root_package = "package_name"

[[tool.importlinter.contracts]]
name = "Domain does not depend on delivery"
type = "forbidden"
source_modules = ["package_name.core", "package_name.models", "package_name.exceptions", "package_name.config"]
forbidden_modules = ["package_name.cli", "package_name.__main__"]
```

Feature layout with layers inside features (`billing` and `search` shown):

```toml
[tool.importlinter]
root_package = "package_name"

[[tool.importlinter.contracts]]
name = "Each feature's core never imports its adapters"
type = "layers"
containers = ["package_name.billing", "package_name.search"]
layers = ["adapters", "core"]

[[tool.importlinter.contracts]]
name = "Feature cores never import delivery or the composition root"
type = "forbidden"
source_modules = ["package_name.billing.core", "package_name.search.core"]
forbidden_modules = ["package_name.cli", "package_name.__main__"]

[[tool.importlinter.contracts]]
name = "Other code reaches billing only through its public surface"
type = "forbidden"
source_modules = ["package_name.search", "package_name.cli", "package_name.__main__"]
forbidden_modules = ["package_name.billing.core", "package_name.billing.adapters"]
allow_indirect_imports = true

[[tool.importlinter.contracts]]
name = "Other code reaches search only through its public surface"
type = "forbidden"
source_modules = ["package_name.billing", "package_name.cli", "package_name.__main__"]
forbidden_modules = ["package_name.search.core", "package_name.search.adapters"]
allow_indirect_imports = true

[[tool.importlinter.contracts]]
name = "Shared code imports no feature, delivery, or composition root"
type = "forbidden"
source_modules = ["package_name.shared"]
forbidden_modules = ["package_name.billing", "package_name.search", "package_name.cli", "package_name.__main__"]
```

`allow_indirect_imports` lets `search` import `package_name.billing` (whose `__init__.py` imports billing's internals) while still rejecting a direct import of `package_name.billing.core`. Add one public-surface contract per feature, and add each new feature to the `shared` contract.

Every module a contract names must exist. Never delete a broken contract to pass; fix the import or move the code.

### pytest and coverage

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = ["--strict-markers", "--strict-config", "-ra", "--import-mode=importlib"]
xfail_strict = true

[tool.coverage.run]
source = ["package_name"]
branch = true

[tool.coverage.report]
fail_under = 90
show_missing = true
skip_covered = true
exclude_also = ["if __name__ == .__main__.:"]
```

### poe (task runner)

```toml
[tool.poe.tasks]
format = { cmd = "ruff format .", help = "Format code" }
format-check = { cmd = "ruff format --check .", help = "Check formatting" }
lint = { cmd = "ruff check .", help = "Lint code" }
lint-fix = { cmd = "ruff check . --fix", help = "Lint and auto-fix" }
typecheck = { cmd = "ty check", help = "Type check (strict)" }
boundaries = { cmd = "lint-imports", help = "Check architecture contracts" }
test = { cmd = "pytest --cov", help = "Run tests with coverage" }
fix = { sequence = ["format", "lint-fix"], help = "Auto-fix formatting and lint" }
check = { sequence = ["format-check", "lint", "typecheck", "boundaries", "test"], help = "Run every quality gate" }
```

Rules:

- Every repeatable command (quality gates, codegen, data refresh, release steps) is a poe task, so humans, agents, and CI run the same thing.
- Run tasks through uv: `uv run poe <task>`; list them with `uv run poe`.
- Tasks that call a helper script point at `scripts/`: `refresh-data = { cmd = "uv run scripts/refresh_data.py", help = "..." }`.
- CI runs `uv sync --locked` then `uv run poe check`.

## Tools by Suite

| Need | Tool |
| --- | --- |
| Unit and integration tests, coverage, random order | pytest, pytest-cov, pytest-randomly |
| Property-based tests | Hypothesis |
| Browser end-to-end tests | Playwright for Python |
| Mutation testing | mutmut (`[tool.mutmut]` in `pyproject.toml`), on a schedule and as an advisory PR diff run, never in `poe check` |
| Architecture boundaries | import-linter |
| Dependency audit | pip-audit |

Add a tool only when its suite applies to the project; add it with `uv add --dev`.

## Verification

After generating or changing code:

```bash
uv sync
uv run poe fix     # Format and auto-fix lint
uv run poe check   # format-check, lint, strict ty, boundaries, tests + coverage: must all pass
```

Fix findings in the code. Never loosen `[tool.ruff]`, `[tool.ty]`, `[tool.importlinter]`, or coverage settings to get a green run.

## .gitignore

```text
__pycache__/
*.py[cod]
.venv/
dist/
build/
*.egg-info/
.ruff_cache/
.pytest_cache/
.coverage
htmlcov/
.env
mutants/
```
