"""Entry point for report-tool."""

from __future__ import annotations

import csv
import sys


class Application:
    """Render CSV from stdin as a Markdown table."""

    @classmethod
    def main(cls) -> None:
        """Run the command."""
        rows = list(csv.reader(sys.stdin))
        for index, row in enumerate(rows):
            sys.stdout.write("| " + " | ".join(row) + " |\n")
            if index == 0:
                sys.stdout.write("|" + " --- |" * len(row) + "\n")
