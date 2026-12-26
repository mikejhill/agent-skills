"""Typed settings for the application."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class RunSettings:
    """Settings for one application run, parsed from the command line."""

    input_path: Path
    max_retries: int = 3
    log_level: str = "INFO"
