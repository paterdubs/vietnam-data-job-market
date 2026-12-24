"""Vietnamese number formatting: decimal comma, dot between thousands."""

MINUS = "−"


def number(value: float, digits: int = 1) -> str:
    text = f"{abs(value):,.{digits}f}".translate(str.maketrans(",.", ".,"))
    # A value that rounds to zero has no sign.
    return MINUS + text if value < 0 and any(c in "123456789" for c in text) else text


def signed(value: float, digits: int = 1) -> str:
    text = number(value, digits)
    return f"+{text}" if value > 0 and any(c in "123456789" for c in text) else text


def count(value: float) -> str:
    return number(value, 0)


def pct(share: float, digits: int = 1) -> str:
    """A 0-1 share as a percentage."""
    return number(share * 100, digits) + "%"


def change_pct(value: float) -> str:
    """A change that is already in percent."""
    return signed(value) + "%"


def points(difference: float) -> str:
    """A difference between two 0-1 shares, in percentage points."""
    return signed(difference * 100) + " điểm %"


def span(low: str, high: str) -> str:
    return f"{low} đến {high}"
