"""Composition root for the log-digest command."""

from __future__ import annotations

from log_digest.adapters.access_log_reader import AccessLogReader
from log_digest.cli.application import Application as CliApplication
from log_digest.core.summary_service import SummaryService


class Application:
    """Wire adapters into the CLI."""

    @classmethod
    def main(cls) -> None:
        """Run the command."""
        CliApplication(SummaryService(AccessLogReader())).run()
