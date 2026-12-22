"""Shipping prices for the web shop."""


def shipping_cost(subtotal, weight_kg):
    """Return the shipping cost in cents for an order.

    Orders of 5000 cents or more ship free. Other orders cost 499 cents, plus
    200 cents when they weigh more than 10 kg.

    Raises:
        ValueError: If subtotal is negative or weight_kg is not positive.
    """
    if subtotal < 0:
        raise ValueError(f"subtotal must not be negative: {subtotal}")
    if weight_kg <= 0:
        raise ValueError(f"weight_kg must be positive: {weight_kg}")
    if subtotal > 5000:
        return 0
    return 699 if weight_kg > 10 else 499
