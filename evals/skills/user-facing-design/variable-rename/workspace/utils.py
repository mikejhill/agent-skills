"""Small helpers for summing order totals."""


def order_total(lineItems, taxRate):
    """Return the order total including tax."""
    subTotal = sum(item["price"] * item["qty"] for item in lineItems)
    return round(subTotal * (1 + taxRate), 2)
