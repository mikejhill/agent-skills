"""Summarize parsed log records."""

from __future__ import annotations

from typing import Protocol


class LogSource(Protocol):
    """Port that yields raw log lines."""

    def lines(self) -> list[str]:
        """Return every log line."""
        ...


class SummaryService:
    """Count requests per status code."""

    def __init__(self, source: LogSource) -> None:
        self._source = source

    def status_counts(self) -> dict[str, int]:
        """Return the number of requests per HTTP status."""
        counts: dict[str, int] = {}
        for line in self._source.lines():
            status = line.split()[-2]
            counts[status] = counts.get(status, 0) + 1
        return counts
