"""Command line for rates."""

import click

from rates.convert import convert_all


@click.command()
@click.argument("currency")
@click.argument("amounts", nargs=-1, type=float, required=True)
def main(currency, amounts):
    """Convert AMOUNTS from US dollars to CURRENCY."""
    for amount in convert_all(amounts, currency):
        click.echo(f"{amount:.2f}")
