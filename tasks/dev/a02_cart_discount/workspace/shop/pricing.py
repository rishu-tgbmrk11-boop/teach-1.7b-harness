DISCOUNTS = {"SAVE10": 10, "SAVE25": 25}


def apply_discount(amount: float, code: str | None) -> float:
    pct = DISCOUNTS.get(code, 0)
    return amount - amount * pct / 10
