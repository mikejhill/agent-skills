"""Work out the period that a report covers."""
from datetime import datetime, timedelta


def month(year, number):
    """Return the first and the last moment of a month."""
    start = datetime(year, number, 1)
    following = datetime(year + number // 12, number % 12 + 1, 1)
    return start, following - timedelta(days=1)
