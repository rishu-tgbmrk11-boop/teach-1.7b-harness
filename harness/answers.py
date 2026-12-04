"""Answer comparison used by every `answer`-type checker."""

from __future__ import annotations


def normalize(answer: str | None) -> str | None:
    """Trim whitespace, then remove ONE pair of matching surrounding ` " or ' (and trim again)."""
    if answer is None:
        return None
    a = answer.strip()
    if len(a) >= 2 and a[0] == a[-1] and a[0] in "`\"'":
        a = a[1:-1].strip()
    return a


def number_matches(answer: str | None, expected: float, tol: float = 1e-6) -> bool:
    a = normalize(answer)
    if a is None:
        return False
    try:
        return abs(float(a) - expected) <= tol
    except ValueError:
        return False


def text_matches(answer: str | None, expected: str) -> bool:
    """Exact, case-sensitive match after normalize()."""
    return normalize(answer) == expected
