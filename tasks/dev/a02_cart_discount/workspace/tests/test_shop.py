from shop.cart import Cart
from shop.pricing import apply_discount


def test_discount_percent():
    assert apply_discount(200.0, "SAVE10") == 180.0


def test_unknown_code_is_ignored():
    assert apply_discount(50.0, "NOPE") == 50.0


def test_cart_total_with_discount():
    c = Cart()
    c.add("pen", 2, 15.0)
    c.add("book", 1, 120.0)
    assert c.total("SAVE10") == 135.0


def test_cart_total_rounds_to_paise():
    c = Cart()
    c.add("gum", 3, 3.33)
    assert c.total() == 9.99
