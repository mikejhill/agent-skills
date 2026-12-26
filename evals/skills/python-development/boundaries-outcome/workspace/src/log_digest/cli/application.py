"""Command-line delivery for log-digest."""

from __future__ import annotations

import json
import sys

from log_digest.core.summary_service import SummaryService


class Application:
    """Print status counts as JSON."""

    def __init__(self, service: SummaryService) -> None:
        self._service = service

    def run(self) -> None:
        """Write the summary to stdout."""
        sys.stdout.write(json.dumps(self._service.status_counts()) + "\n")
