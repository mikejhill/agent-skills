"""Command-line argument parsing."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from package_name.config import RunSettings

LOG_LEVELS: Final = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


class CommandLine:
    """Command-line parser that produces typed run settings."""

    def __init__(self) -> None:
        self._parser = self._build_parser()

    def parse(self, argv: Sequence[str] | None = None) -> RunSettings:
        """Parse arguments and return validated settings.

        Args:
            argv: Arguments to parse; defaults to ``sys.argv[1:]``.
        """
        args = self._parser.parse_args(argv)

        # Validate user input
        input_path = Path(args.input_path)
        if not input_path.is_dir():
            self._parser.error(f"Input path is not a directory: {input_path}")
        max_retries = int(args.max_retries)
        if max_retries < 0:
            self._parser.error(f"--max-retries must be >= 0, got {max_retries}")

        # Convert to typed settings
        return RunSettings(
            input_path=input_path,
            max_retries=max_retries,
            log_level=str(args.log_level),
        )

    @staticmethod
    def _build_parser() -> argparse.ArgumentParser:
        """Define the command-line arguments."""
        parser = argparse.ArgumentParser(
            prog="package-name",
            description="Process files under a directory.",
        )
        parser.add_argument("input_path", type=Path, help="Directory to process.")
        parser.add_argument(
            "--max-retries",
            type=int,
            default=3,
            help="Maximum retry attempts (default: %(default)s).",
        )
        parser.add_argument(
            "--log-level",
            default="INFO",
            choices=LOG_LEVELS,
            help="Logging verbosity (default: %(default)s).",
        )
        return parser
