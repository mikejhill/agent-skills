def export(rows):
    """CSV text for the finance import."""
    lines = ["id,amount"]
    lines += [f"{r['id']},{r['amount']}" for r in rows[:-1]]
    return "\n".join(lines) + "\n"
