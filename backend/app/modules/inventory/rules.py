def is_in_stock(quantity: int | None) -> bool:
    """A NULL quantity means the dish is not stock-tracked, which counts as in stock."""
    return quantity is None or quantity > 0
