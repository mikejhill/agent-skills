"""Tests for command-line parsing and the application entry point."""

from __future__ import annotations

from pathlib import Path

import pytest

from package_name.__main__ import Application
from package_name.cli import CommandLine


class TestCommandLine:
    """Tests for CommandLine."""

    def test_parses_defaults(self, tmp_path: Path) -> None:
        """Only the input path is required; other settings use defaults."""
        settings = CommandLine().parse([str(tmp_path)])

        assert settings.input_path == tmp_path
        assert settings.max_retries == 3
        assert settings.log_level == "INFO"

    def test_parses_options(self, tmp_path: Path) -> None:
        """Options override the defaults."""
        settings = CommandLine().parse(
            [str(tmp_path), "--max-retries", "5", "--log-level", "DEBUG"]
        )

        assert settings.max_retries == 5
        assert settings.log_level == "DEBUG"

    def test_rejects_missing_directory(self, tmp_path: Path) -> None:
        """A missing input directory exits with usage error code 2."""
        with pytest.raises(SystemExit) as excinfo:
            CommandLine().parse([str(tmp_path / "missing")])

        assert excinfo.value.code == 2

    @pytest.mark.parametrize(
        "options",
        [
            pytest.param(["--max-retries", "-1"], id="negative-retries"),
            pytest.param(["--max-retries", "many"], id="non-integer-retries"),
            pytest.param(["--log-level", "LOUD"], id="unknown-log-level"),
        ],
    )
    def test_rejects_invalid_options(self, tmp_path: Path, options: list[str]) -> None:
        """Invalid options exit with usage error code 2."""
        with pytest.raises(SystemExit) as excinfo:
            CommandLine().parse([str(tmp_path), *options])

        assert excinfo.value.code == 2


class TestApplication:
    """Tests for Application."""

    def test_run_writes_results_to_stdout(
        self, sample_dir: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A successful run writes one line per entry and returns 0."""
        exit_code = Application().run([str(sample_dir)])

        assert exit_code == 0
        assert capsys.readouterr().out.splitlines() == [
            "file1.txt\tsuccess",
            "file2.txt\tsuccess",
            "subdir\tskipped",
        ]

    def test_main_exits_with_run_status(self, sample_dir: Path) -> None:
        """Main exits with the code returned by run."""
        with pytest.raises(SystemExit) as excinfo:
            Application.main([str(sample_dir)])

        assert excinfo.value.code == 0
