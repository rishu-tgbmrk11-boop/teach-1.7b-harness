from .pricing import apply_discount


class Cart:
    def __init__(self):
        self.items = []

    def add(self, name: str, qty: int, unit_price: float) -> None:
        self.items.append((name, qty, unit_price))

    def total(self, code: str | None = None) -> float:
        subtotal = sum(qty * price for _, qty, price in self.items)
        return round(apply_discount(subtotal, code), 2)
