"""Data models for processing results."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class Status(StrEnum):
    """Outcome of processing one item."""

    SUCCESS = "success"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ProcessingResult:
    """Result of processing a single item."""

    source: Path
    status: Status
    message: str = ""


@dataclass(slots=True)
class ProcessingSummary:
    """Accumulated results of a processing run."""

    results: list[ProcessingResult] = field(default_factory=list)

    @property
    def succeeded(self) -> int:
        """Number of successful results."""
        return sum(1 for result in self.results if result.status is Status.SUCCESS)

    @property
    def failed(self) -> int:
        """Number of failed results."""
        return sum(1 for result in self.results if result.status is Status.FAILED)

    def add(self, result: ProcessingResult) -> None:
        """Record a result."""
        self.results.append(result)
