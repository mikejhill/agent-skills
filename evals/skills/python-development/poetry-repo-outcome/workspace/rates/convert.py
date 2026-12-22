"""Conversion functions."""

RATES = {"EUR": 0.91, "GBP": 0.78, "JPY": 151.2}


def convert(amount, currency):
    """Return amount, in US dollars, converted to currency."""
    if currency not in RATES:
        raise ValueError(f"Unknown currency: {currency}")
    return round(amount * RATES[currency], 2)


def convert_all(amounts, currency):
    """Convert every amount to currency."""
    return [convert(amount, currency) for amount in amounts]
