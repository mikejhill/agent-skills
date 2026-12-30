"""Select the sales of one month."""
from periods import month


def rows(sales, year, number):
    start, end = month(year, number)
    return [sale for sale in sales if start <= sale["time"] <= end]
