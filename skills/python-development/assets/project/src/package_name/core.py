"""Core processing logic."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from package_name.exceptions import ConfigurationError, ProcessingError
from package_name.models import ProcessingResult, ProcessingSummary, Status

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ProcessorConfig:
    """Settings for Processor."""

    input_path: Path
    max_retries: int = 3


class Processor:
    """Process every entry under the configured input directory."""

    def __init__(self, config: ProcessorConfig) -> None:
        self._config = config
        self._validate()

    @property
    def config(self) -> ProcessorConfig:
        """The processor's configuration."""
        return self._config

    def run(self) -> ProcessingSummary:
        """Process all entries and return a summary."""
        summary = ProcessingSummary()
        items = self._discover()
        logger.info("Processing %d items in %s", len(items), self._config.input_path)

        for item in items:
            summary.add(self._process(item))

        logger.info("Done: %d succeeded, %d failed", summary.succeeded, summary.failed)
        return summary

    # Internals

    def _validate(self) -> None:
        """Fail fast on invalid configuration."""
        if not self._config.input_path.is_dir():
            msg = f"Input path is not a directory: {self._config.input_path}"
            raise ConfigurationError(msg)
        if self._config.max_retries < 0:
            msg = f"max_retries must be >= 0, got {self._config.max_retries}"
            raise ConfigurationError(msg)

    def _discover(self) -> list[Path]:
        """List entries to process, sorted for stable output."""
        return sorted(self._config.input_path.iterdir())

    def _process(self, item: Path) -> ProcessingResult:
        """Process one entry."""
        if not item.is_file():
            return ProcessingResult(source=item, status=Status.SKIPPED)
        try:
            size = item.stat().st_size
        except OSError as err:
            raise ProcessingError(item=str(item), reason=str(err)) from err
        return ProcessingResult(
            source=item, status=Status.SUCCESS, message=f"{size} bytes"
        )
