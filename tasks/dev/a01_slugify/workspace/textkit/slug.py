import re


def slugify(text: str, max_length: int = 80) -> str:
    """Lowercase, replace every run of non-alphanumeric characters with one dash, trim dashes."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9]", "-", text)
    text = text.strip("-")
    return text[:max_length]
