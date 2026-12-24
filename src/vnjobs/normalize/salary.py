"""Read a free-text salary into typed amounts, or say why it cannot be read.

Every part of the string has to be accounted for: a word that is not understood makes the
whole value ``unparsed``, because a partly read salary looks valid and is often wrong.
"""

import math
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class Status(StrEnum):
    OK = "ok"
    NOT_DISCLOSED = "not_disclosed"
    NEGOTIABLE = "negotiable"
    IMPLAUSIBLE = "implausible"
    UNPARSED = "unparsed"


class Currency(StrEnum):
    VND = "VND"
    USD = "USD"


class Period(StrEnum):
    MONTH = "month"
    WEEK = "week"
    DAY = "day"
    HOUR = "hour"


class UnparsedReason(StrEnum):
    UNRECOGNIZED = "unrecognized_text"
    NO_UNIT = "no_unit"
    AMBIGUOUS_NUMBER = "ambiguous_number"
    MIXED_SCALE = "unit_missing_on_one_end"
    CONFLICTING_UNITS = "conflicting_units"
    REVERSED_RANGE = "reversed_range"
    NO_PERIOD = "no_period_for_thousands"


# Bounds apply to monthly VND amounts and are themselves still plausible.
MAX_PLAUSIBLE_MONTHLY_VND = 200_000_000
MIN_PLAUSIBLE_MONTHLY_VND = 1_000_000

# Wording that still means "to be agreed" when it is not one of the known phrases.
_NEGOTIABLE_WORDS = ("thoa thuan", "thuong luong", "canh tranh", "negotiable")

# A dong amount written without any unit is only unambiguous when it is this large.
MIN_UNLABELLED_VND = 1_000_000

# Longer than any real salary field; also keeps absurd digit runs away from arithmetic.
MAX_TEXT_LENGTH = 200

_VND_PER_MILLION = 1_000_000


@dataclass(frozen=True)
class SalaryResult:
    """One parsed salary; amounts are whole units of ``currency``, never millions."""

    status: Status
    min: int | None = None
    max: int | None = None
    currency: Currency | None = None
    period: Period | None = None
    is_one_sided: bool = False
    reason: UnparsedReason | None = None


class _Unreadable(Exception):
    def __init__(self, reason: UnparsedReason) -> None:
        super().__init__(reason)
        self.reason = reason


# The keys below are compared after folding: lower case, no diacritics, single spaces.
_NOT_DISCLOSED_TEXTS = frozenset(
    {"", "vnd month", "dang cap nhat", "you'll love it", "you'll surely love it"}
)
_NEGOTIABLE_TEXTS = frozenset(
    {
        "thoa thuan",
        "thuong luong",
        "canh tranh",
        "negotiable",
        "theo thoa thuan",
        "thoa thuan theo nang luc",
        "luong thoa thuan",
        "muc luong thoa thuan",
        "thoa thuan theo thu nhap",
        "thoa thuan trong qua trinh phong van tuy nang luc",
        "tuy nang luc",
        "theo nang luc trao doi truc tiep khi phong van",
        "competitive salary + allowances + sales commission",
    }
)

_DASHES = str.maketrans(dict.fromkeys("‐‑‒–—―−", "-") | {"’": "'", "\u200b": " ", "\ufeff": " "})

# Additions on top of the stated pay. They carry no amount, so the base stays exact.
_EXTRAS = re.compile(
    r"(\s*\+\s*(thuong( theo hieu qua cong viec| theo don hang)?|phu cap|kpi|pc|(% )?hoa hong)"
    r"|\s*\+\+)+$"
)
_REMARK = re.compile(r"\s+(hoac thoa thuan( tuy theo kinh nghiem)?|net|gross|luong cung)$")
_LABELS = re.compile(r"^((luong cung|lc|cung|co ban|khoi diem|chinh thuc|thu nhap|luong) )+")
_PERIOD = re.compile(r"(\s*/\s*|(?<=vnd) )(?P<word>thang|month|tuan|week|ngay|day|gio|hour)$")
_PERIODS = {
    "thang": Period.MONTH,
    "month": Period.MONTH,
    "tuan": Period.WEEK,
    "week": Period.WEEK,
    "ngay": Period.DAY,
    "day": Period.DAY,
    "gio": Period.HOUR,
    "hour": Period.HOUR,
}
_LOWER_BOUND = re.compile(r"^(tren|tu) ")
_UPPER_BOUND = re.compile(r"^(duoi|toi|len den|len toi|upto|up to) ")
_AND_ABOVE = re.compile(r" tro len$")


def _amount(prefix: str) -> str:
    return (
        rf"(?P<{prefix}dollar>\$\s*)?"
        rf"(?P<{prefix}number>[0-9]+(?:[.,][0-9]+)*)"
        rf"(?:\s*(?P<{prefix}scale>trieu|tr|m|nghin|k)(?![a-z]))?"
        rf"(?:\s*(?P<{prefix}unit>vnd|dong|d|₫|usd|\$)(?![a-z]))?"
    )


_AMOUNTS = re.compile(
    _amount("a_") + rf"(?:\s*(?:-\s*duoi |-|den |toi\s*<|toi )\s*{_amount('b_')})?"
)

_SCALES = {"trieu": 10**6, "tr": 10**6, "m": 10**6, "nghin": 10**3, "k": 10**3}
_UNITS = {
    "vnd": Currency.VND,
    "dong": Currency.VND,
    "d": Currency.VND,
    "₫": Currency.VND,
    "usd": Currency.USD,
    "$": Currency.USD,
}
_GROUPED = re.compile(r"[1-9][0-9]{0,2}(?:([.,])[0-9]{3})(?:\1[0-9]{3})*")
_INTEGER = re.compile(r"[0-9]{1,15}")
_DECIMAL = re.compile(r"[0-9]{1,9}[.,][0-9]{1,2}")


@dataclass(frozen=True)
class _Amount:
    number: str
    scale: str | None
    currency: Currency | None


def _fold(text: str) -> str:
    """Lower-case, strip Vietnamese diacritics and tidy spaces, dashes and end dots."""
    composed = unicodedata.normalize("NFC", text).translate(_DASHES).casefold()
    decomposed = unicodedata.normalize("NFD", composed.replace("đ", "d"))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.split()).rstrip(" .")


def _number_value(number: str, scale: str | None) -> Decimal:
    factor = _SCALES.get(scale, 1)
    if _INTEGER.fullmatch(number):
        return Decimal(number) * factor
    # "1,500 trieu" is 1.5 million in Vietnamese and 1,500 million in English.
    if factor != 10**6 and _GROUPED.fullmatch(number):
        return Decimal(number.replace(".", "").replace(",", "")) * factor
    if factor != 1 and _DECIMAL.fullmatch(number):
        return Decimal(number.replace(",", ".")) * factor
    raise _Unreadable(UnparsedReason.AMBIGUOUS_NUMBER)


def _split_period(text: str) -> tuple[str, Period | None]:
    found = _PERIOD.search(text)
    if not found:
        return text, None
    return text[: found.start()], _PERIODS[found["word"]]


def _split_bound(text: str) -> tuple[str, str | None]:
    """Return the text without its bound word, plus ``lower``, ``upper``, ``from`` or None."""
    if found := _UPPER_BOUND.match(text):
        return text[found.end() :], "upper"
    if found := _LOWER_BOUND.match(text):
        rest = text[found.end() :]
        # "tu 20 trieu tro len" says the same thing twice.
        if above := _AND_ABOVE.search(rest):
            return rest[: above.start()], "lower"
        # Only "tu" also introduces a two-ended range: "tu 12 - 15 trieu".
        return rest, "from" if found[1] == "tu" else "lower"
    if found := _AND_ABOVE.search(text):
        return text[: found.start()], "lower"
    return text, None


def _match_amounts(text: str) -> list[_Amount]:
    found = _AMOUNTS.fullmatch(text)
    if not found:
        raise _Unreadable(UnparsedReason.UNRECOGNIZED)
    amounts = []
    for prefix in ("a_", "b_"):
        if found[f"{prefix}number"] is None:
            continue
        units = {_UNITS[u.strip()] for u in (found[f"{prefix}dollar"], found[f"{prefix}unit"]) if u}
        if len(units) > 1:
            raise _Unreadable(UnparsedReason.CONFLICTING_UNITS)
        amounts.append(
            _Amount(found[f"{prefix}number"], found[f"{prefix}scale"], next(iter(units), None))
        )
    return amounts


def _currency_of(amounts: list[_Amount]) -> Currency | None:
    """Return the currency the string names; millions and Vietnamese words imply dong."""
    stated = {amount.currency for amount in amounts if amount.currency}
    scales = {amount.scale for amount in amounts}
    dollar_in_dong_words = Currency.USD in stated and scales & {"trieu", "tr", "m", "nghin"}
    if len(stated) > 1 or dollar_in_dong_words:
        raise _Unreadable(UnparsedReason.CONFLICTING_UNITS)
    if stated:
        currency = next(iter(stated))
    else:
        currency = Currency.VND if scales & {"trieu", "tr", "nghin"} else None
    # A bare "m" or "k" says how much but not of what.
    if currency is None and scales & {"m", "k"}:
        raise _Unreadable(UnparsedReason.NO_UNIT)
    return currency


def _values_of(amounts: list[_Amount]) -> tuple[list[int], Currency]:
    currency = _currency_of(amounts)
    scales = [amount.scale for amount in amounts]
    shared = len(amounts) == 2 and scales[0] is None and scales[1] is not None
    if len(amounts) == 2 and scales[0] is not None and scales[1] is None:
        raise _Unreadable(UnparsedReason.MIXED_SCALE)
    if shared:
        scales = [scales[1], scales[1]]
    try:
        exact = [_number_value(a.number, s) for a, s in zip(amounts, scales, strict=True)]
    except _Unreadable as error:
        # Without any unit, the missing unit is the first thing wrong with "11.5 - 200".
        if currency is None:
            raise _Unreadable(UnparsedReason.NO_UNIT) from error
        raise
    values = [int(value) for value in exact]
    if shared and values[0] > values[1] > 0:
        raise _Unreadable(UnparsedReason.REVERSED_RANGE)
    if currency is None:
        if any(0 < value < MIN_UNLABELLED_VND for value in values) or not any(values):
            raise _Unreadable(UnparsedReason.NO_UNIT)
        currency = Currency.VND
    # "13-16.000.000 VND": the short end is probably in millions, which nothing says.
    if currency is Currency.VND and not any(scales):
        small = [value for value in values if 0 < value < 1000]
        if small and any(value >= MIN_UNLABELLED_VND for value in values):
            raise _Unreadable(UnparsedReason.MIXED_SCALE)
    return values, currency


def _ends(values: list[int], bound: str | None) -> tuple[int | None, int | None]:
    """Turn the amounts into (min, max); a zero means that end was left empty."""
    if len(values) == 2:
        if bound in ("lower", "upper"):
            raise _Unreadable(UnparsedReason.UNRECOGNIZED)
        return values[0] or None, values[1] or None
    value = values[0] or None
    if bound is None:
        return value, value
    return (None, value) if bound == "upper" else (value, None)


def _is_implausible(low: int | None, high: int | None) -> bool:
    present = [value for value in (low, high) if value is not None]
    if low is not None and high is not None and low > high:
        return True
    if high is not None and high > MAX_PLAUSIBLE_MONTHLY_VND:
        return True
    if high is not None and high < MIN_PLAUSIBLE_MONTHLY_VND:
        return True
    return len(present) == 1 and not (
        MIN_PLAUSIBLE_MONTHLY_VND <= present[0] <= MAX_PLAUSIBLE_MONTHLY_VND
    )


def _read_amounts(text: str) -> SalaryResult:
    text = _REMARK.sub("", _EXTRAS.sub("", text))
    text = _LABELS.sub("", text)
    text, period = _split_period(text)
    text, bound = _split_bound(text)
    amounts = _match_amounts(text)
    values, currency = _values_of(amounts)
    low, high = _ends(values, bound)
    if low is None and high is None:
        return SalaryResult(Status.NOT_DISCLOSED)
    if period is None:
        scales = {amount.scale for amount in amounts} - {None}
        if scales and scales <= {"nghin", "k"}:
            raise _Unreadable(UnparsedReason.NO_PERIOD)
        period = Period.MONTH
    monthly_dong = currency is Currency.VND and period is Period.MONTH
    if not monthly_dong and low is not None and high is not None and low > high:
        raise _Unreadable(UnparsedReason.REVERSED_RANGE)
    status = Status.IMPLAUSIBLE if monthly_dong and _is_implausible(low, high) else Status.OK
    return SalaryResult(status, low, high, currency, period, (low is None) != (high is None))


def parse_salary(text: str | None) -> SalaryResult:
    """Parse one salary field. Never raises for any string or ``None``."""
    if text is None:
        return SalaryResult(Status.NOT_DISCLOSED)
    if len(text) > MAX_TEXT_LENGTH:
        return SalaryResult(Status.UNPARSED, reason=UnparsedReason.UNRECOGNIZED)
    folded = _fold(text)
    if folded in _NOT_DISCLOSED_TEXTS:
        return SalaryResult(Status.NOT_DISCLOSED)
    if folded in _NEGOTIABLE_TEXTS:
        return SalaryResult(Status.NEGOTIABLE)
    # Text with no digit states no pay: "Thực tập", "Không giới hạn".
    if not any(c.isdigit() for c in folded) and not any(w in folded for w in _NEGOTIABLE_WORDS):
        return SalaryResult(Status.NOT_DISCLOSED)
    try:
        return _read_amounts(folded)
    except _Unreadable as error:
        return SalaryResult(Status.UNPARSED, reason=error.reason)


def monthly_million_vnd(salary: SalaryResult, usd_to_vnd: float | None = None) -> float | None:
    """Return ``sqrt(min * max)`` in million dong per month, or None when not comparable.

    Dollar salaries are only converted when the caller supplies an exchange rate.
    """
    if salary.status is not Status.OK or salary.period is not Period.MONTH:
        return None
    if salary.min is None or salary.max is None:
        return None
    rate = 1.0 if salary.currency is Currency.VND else usd_to_vnd
    if rate is None:
        return None
    return math.sqrt(salary.min * salary.max) * rate / _VND_PER_MILLION
