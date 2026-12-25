"""Tests for the core processing logic."""

from __future__ import annotations

from pathlib import Path

import pytest

from package_name.core import Processor, ProcessorConfig
from package_name.exceptions import ConfigurationError
from package_name.models import Status


class TestProcessor:
    """Tests for Processor."""

    def test_run_processes_files_and_skips_directories(self, sample_dir: Path) -> None:
        """Files succeed and directories are skipped."""
        processor = Processor(ProcessorConfig(input_path=sample_dir))

        summary = processor.run()

        statuses = {result.source.name: result.status for result in summary.results}
        assert statuses == {
            "file1.txt": Status.SUCCESS,
            "file2.txt": Status.SUCCESS,
            "subdir": Status.SKIPPED,
        }

    def test_rejects_missing_directory(self, tmp_path: Path) -> None:
        """A missing input directory raises ConfigurationError."""
        with pytest.raises(ConfigurationError, match="not a directory"):
            Processor(ProcessorConfig(input_path=tmp_path / "missing"))

    def test_rejects_negative_retries(self, tmp_path: Path) -> None:
        """Negative max_retries raises ConfigurationError."""
        with pytest.raises(ConfigurationError, match="max_retries"):
            Processor(ProcessorConfig(input_path=tmp_path, max_retries=-1))

    @pytest.mark.parametrize("count", [0, 1, 5])
    def test_counts_every_file(self, tmp_path: Path, count: int) -> None:
        """Every file produces one successful result."""
        for index in range(count):
            (tmp_path / f"file{index}.txt").write_text("data", encoding="utf-8")

        summary = Processor(ProcessorConfig(input_path=tmp_path)).run()

        assert summary.succeeded == count
        assert summary.failed == 0
