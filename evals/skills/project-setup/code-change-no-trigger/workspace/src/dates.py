"""Date helpers."""

import datetime


def parse_date(text: str) -> datetime.date:
    """Parse an ISO date such as 2026-12-18."""
    return datetime.date.fromisoformat(text.strip())
