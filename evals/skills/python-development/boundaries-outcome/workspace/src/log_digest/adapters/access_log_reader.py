"""Read access logs from standard input."""

from __future__ import annotations

import sys


class AccessLogReader:
    """LogSource backed by standard input."""

    def lines(self) -> list[str]:
        """Return every line from standard input."""
        return sys.stdin.read().splitlines()
