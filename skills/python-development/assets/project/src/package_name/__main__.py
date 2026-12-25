"""Application entry point."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence

from package_name.cli import CommandLine
from package_name.config import RunSettings
from package_name.core import Processor, ProcessorConfig
from package_name.exceptions import AppError

logger = logging.getLogger(__name__)


class Application:
    """Command-line application: wires settings, logging, and services."""

    @classmethod
    def main(cls, argv: Sequence[str] | None = None) -> None:
        """Run the application and exit with its status code."""
        sys.exit(cls().run(argv))

    def run(self, argv: Sequence[str] | None = None) -> int:
        """Run once and return a process exit code."""
        settings = CommandLine().parse(argv)
        self._configure_logging(settings)

        # Process
        config = ProcessorConfig(
            input_path=settings.input_path, max_retries=settings.max_retries
        )
        try:
            summary = Processor(config).run()
        except AppError:
            logger.exception("Run failed")
            return 1
        except KeyboardInterrupt:
            logger.warning("Interrupted")
            return 130

        # Program output
        for result in summary.results:
            sys.stdout.write(f"{result.source.name}\t{result.status}\n")
        return 0

    @staticmethod
    def _configure_logging(settings: RunSettings) -> None:
        """Send log records to stderr at the requested level."""
        logging.basicConfig(
            level=settings.log_level,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
            stream=sys.stderr,
        )


if __name__ == "__main__":
    Application.main()
