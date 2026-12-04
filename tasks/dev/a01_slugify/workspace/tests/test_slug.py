from textkit.slug import slugify


def test_basic():
    assert slugify("Hello World") == "hello-world"


def test_punctuation_and_spaces():
    assert slugify("  Inter IIT: Tech Meet 15.0!  ") == "inter-iit-tech-meet-15-0"


def test_repeated_separators():
    assert slugify("a -- b __ c") == "a-b-c"


def test_max_length_does_not_end_with_dash():
    assert slugify("alpha beta gamma", max_length=11) == "alpha-beta"
