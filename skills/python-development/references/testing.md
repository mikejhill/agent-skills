# Testing

pytest standards for FullProject (and for Scripts that grow tests — at which point promote them to a FullProject). Test design (one behaviour per test, naming, boundaries, test data, anti-patterns) follows any standards the user has for designing tests; this file covers how to apply them with pytest. Where none exist, the rules below stand alone.

## Layout

```text
tests/
├── conftest.py         # Shared fixtures
├── fixtures/           # Static data files (sample JSON, CSV, ...)
├── test_cli.py         # Mirrors src/package_name/cli.py
├── test_core.py        # Mirrors src/package_name/core.py
└── subpackage/
    └── test_module.py  # Mirrors src/package_name/subpackage/module.py
```

No `tests/__init__.py`: pytest runs with `--import-mode=importlib` (see [project-setup.md](project-setup.md)), and the package is imported from the installed `src/` layout.

## Rules

- Test files `test_<module>.py`; group tests in classes `Test<ClassUnderTest>` mirroring the source classes.
- Test methods `test_<behaviour>` with a one-line docstring stating the expected behaviour.
- Every public class and method has tests for:
    1. the happy path,
    2. error paths (`pytest.raises(SpecificError, match=...)`),
    3. edge cases (empty input, boundaries, `None`).
- `@pytest.mark.parametrize` when the same logic runs over 3+ inputs; use `ids=` or `pytest.param(..., id=...)` when values aren't self-describing.
- One behaviour per test; several asserts are fine when they check one outcome.
- Arrange / Act / Assert — separate the three with blank lines, no comments needed.
- Use `tmp_path` for filesystem work, `monkeypatch` for env vars and attributes, `capsys` for stdout, `caplog` for logs.
- Test through public APIs; don't test private methods directly.
- Mock only at process boundaries (network, clock, subprocess). Prefer injecting a fake collaborator via the constructor over `unittest.mock.patch`.
- Tests must be deterministic: no real network, no sleeps, no reliance on wall-clock time or test order. pytest-randomly shuffles the order and reseeds `random` on every run; rerun a failure with `--randomly-seed=<seed>` (or `--randomly-seed=last`).
- Coverage ≥ 90% with branch coverage (`uv run poe test`); a drop below fails the run.
- Register custom markers in `[tool.pytest.ini_options] markers`; `--strict-markers` rejects unregistered ones.

## Fixtures

Fixtures are the one place module-level functions are expected.

```python
"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def sample_dir(tmp_path: Path) -> Path:
    """Directory with two text files and one subdirectory."""
    (tmp_path / "file1.txt").write_text("content", encoding="utf-8")
    (tmp_path / "file2.txt").write_text("content", encoding="utf-8")
    (tmp_path / "subdir").mkdir()
    return tmp_path
```

- One concern per fixture; return the resource the test needs.
- Shared fixtures in `conftest.py`; single-file fixtures stay in that test file.
- Use `yield` fixtures for teardown.
- Load static data from `tests/fixtures/` via a fixture that resolves `Path(__file__).parent / "fixtures"`.

## Example

```python
class TestProcessor:
    """Tests for Processor."""

    def test_run_returns_only_files(self, sample_dir: Path) -> None:
        """Run returns regular files and skips directories."""
        processor = Processor(ProcessorConfig(input_path=sample_dir))

        result = processor.run()

        assert [path.name for path in result] == ["file1.txt", "file2.txt"]

    def test_rejects_missing_directory(self, tmp_path: Path) -> None:
        """A missing input directory raises ConfigurationError."""
        with pytest.raises(ConfigurationError, match="not a directory"):
            Processor(ProcessorConfig(input_path=tmp_path / "missing"))

    @pytest.mark.parametrize("count", [0, 1, 5])
    def test_handles_any_file_count(self, tmp_path: Path, count: int) -> None:
        """Run returns one entry per file for any count."""
        for index in range(count):
            (tmp_path / f"file{index}.txt").write_text("data", encoding="utf-8")

        result = Processor(ProcessorConfig(input_path=tmp_path)).run()

        assert len(result) == count
```

## Beyond Unit Tests

| Suite | How |
| --- | --- |
| Adapters against real technology | `tmp_path`, local servers, or containers; separate directory (`tests/integration/`) and a registered marker |
| Property-based | Hypothesis `@given(...)` on a test method |
| Browser end to end | Playwright for Python, in `tests/e2e/` |
| Installed package | Build with `uv build`, install the wheel in a fresh environment (`uv run --isolated --no-project --with dist/<wheel> <command>`, so the source project is not installed), and run the entry point |
| Mutation | mutmut on a schedule and as an advisory PR diff run, never in `poe check` ([project-setup.md](project-setup.md#tools-by-suite)) |

Keep slower suites runnable on their own, by directory and marker.

### mutmut

mutmut copies the project to its output folder (`mutants_dir`, by default `mutants/`) and runs the suite there. With the default `process_isolation`, it does so several times in one process. A test can pass in CI and still stop every mutation run:

- `also_copy` in `[tool.mutmut]` lists every path that a selected test reads and that mutmut does not copy itself (it copies the source, `tests/`, and `pyproject.toml`), for example `docs/`, `scripts/`, or `.github/`. List a nested file's folder, not the file. A missing path shows as `failed to collect stats`.
- Each test passes the second time too. A failure shows as `Failed to run clean test`. Usual causes: `pop` on a parametrized list, a temporary package left in `sys.modules`, and a library default bound to `sys.stderr` at import, which pytest closes after the first run.
- After adding a test that reads a new path or changes shared state, delete mutmut's output folder and run `mutmut run '<package>.<small module>.*'`. Without the delete, mutmut reuses its saved stats and skips the first of the two runs, so a broken test can look fixed. The fresh run finds the first kind in the whole suite, and the second kind only in tests that cover the chosen module.
- To split a run into CI shards, select mutants by the last digit of their number: `mutmut run "*__mutmut_*$DIGIT"`, for the digits 0 to 9. That covers new modules without a change. mutmut fails a shard that matches nothing, so digit 0 needs a function with at least ten mutants. `mutmut results --all true` lists every mutant, the other shards' as `not checked`, so keep only the shard's own lines before scoring them together. Leave `mutate_only_covered_lines` off: mutmut numbers mutants after that filter, so runners with slightly different coverage would test one mutant twice and miss another.
