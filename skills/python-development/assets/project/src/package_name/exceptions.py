"""Exception hierarchy for the application."""

from __future__ import annotations


class AppError(Exception):
    """Base class for all expected application errors."""


class ConfigurationError(AppError):
    """Configuration is invalid or missing."""


class ProcessingError(AppError):
    """Processing a single item failed."""

    def __init__(self, item: str, reason: str) -> None:
        super().__init__(f"Failed to process '{item}': {reason}")
        self.item = item
        self.reason = reason
