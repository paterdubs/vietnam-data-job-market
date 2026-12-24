"""Read the experience field into a range of years, or say why it cannot be read.

The whole string has to match one known shape: a number picked out of unknown wording
would look like a requirement and is often something else.
"""

import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum


class Status(StrEnum):
    OK = "ok"
    NOT_REQUIRED = "not_required"
    NOT_SPECIFIED = "not_specified"
    UNPARSED = "unparsed"


class UnparsedReason(StrEnum):
    UNRECOGNIZED = "unrecognized_text"
    REVERSED_RANGE = "reversed_range"
    IMPLAUSIBLE = "implausible_years"


# Longer careers than this are a typing error rather than a requirement.
MAX_PLAUSIBLE_YEARS = 50.0

# Longer than any real value of the field.
MAX_TEXT_LENGTH = 100

_MONTHS_PER_YEAR = 12


@dataclass(frozen=True)
class ExperienceResult:
    """Required experience in years; ``None`` means no bound or not known."""

    status: Status
    min: float | None = None
    max: float | None = None
    reason: UnparsedReason | None = None


# Patterns run on folded text: lower case, no diacritics, single spaces.
_NOT_REQUIRED = frozenset(
    {"khong", "khong yeu cau", "khong yeu cau kinh nghiem", "chua co kinh nghiem"}
)
_NOT_SPECIFIED = frozenset(
    {"", "yeu cau ung vien co kinh nghiem", "yeu cau co kinh nghiem", "co kinh nghiem"}
)

_NUMBER = r"[0-9]{1,3}(?:[.,][0-9]{1,2})?"
_UNIT = r"(?:nam|thang)"
_RANGE = re.compile(
    rf"(?:tu )?(?P<low>{_NUMBER})(?: (?P<low_unit>{_UNIT}))? ?(?:-|den) ?"
    rf"(?P<high>{_NUMBER}) (?P<unit>{_UNIT})"
)
_UPPER = re.compile(rf"(?:duoi|<|len den|toi da|toi) ?(?P<high>{_NUMBER}) (?P<unit>{_UNIT})")
_LOWER = re.compile(rf"(?:tren|hon|tu|>|it nhat|toi thieu) ?(?P<low>{_NUMBER}) (?P<unit>{_UNIT})")
_AND_ABOVE = re.compile(rf"(?P<low>{_NUMBER}) (?P<unit>{_UNIT}) tro len")
_EXACT = re.compile(rf"(?P<low>{_NUMBER}) (?P<unit>{_UNIT})")
_SUFFIX = re.compile(r" kinh nghiem$")


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(plain.replace("–", "-").replace("—", "-").split()).strip(" .")


def _years(number: str, unit: str) -> float:
    value = float(number.replace(",", "."))
    return value / _MONTHS_PER_YEAR if unit == "thang" else value


def _bounded(low: float | None, high: float | None) -> ExperienceResult:
    if any(value is not None and value > MAX_PLAUSIBLE_YEARS for value in (low, high)):
        return ExperienceResult(Status.UNPARSED, reason=UnparsedReason.IMPLAUSIBLE)
    if low is not None and high is not None and low > high:
        return ExperienceResult(Status.UNPARSED, reason=UnparsedReason.REVERSED_RANGE)
    return ExperienceResult(Status.OK, low, high)


def _match_shape(text: str) -> ExperienceResult | None:
    if match := _RANGE.fullmatch(text):
        unit = match["unit"]
        low = _years(match["low"], match["low_unit"] or unit)
        return _bounded(low, _years(match["high"], unit))
    if match := _UPPER.fullmatch(text):
        return _bounded(0.0, _years(match["high"], match["unit"]))
    if match := _LOWER.fullmatch(text) or _AND_ABOVE.fullmatch(text):
        return _bounded(_years(match["low"], match["unit"]), None)
    if match := _EXACT.fullmatch(text):
        value = _years(match["low"], match["unit"])
        return _bounded(value, value)
    return None


def parse_experience(text: str | None) -> ExperienceResult:
    """Return the minimum and maximum years asked for by one experience string."""
    if text is not None and len(text) > MAX_TEXT_LENGTH:
        return ExperienceResult(Status.UNPARSED, reason=UnparsedReason.UNRECOGNIZED)
    folded = _fold(text or "")
    # Whole phrases are looked up first: some of them end in the words the suffix strips.
    if folded not in _NOT_SPECIFIED:
        folded = _SUFFIX.sub("", folded)
    if folded in _NOT_REQUIRED:
        return ExperienceResult(Status.NOT_REQUIRED, 0.0, 0.0)
    if folded in _NOT_SPECIFIED:
        return ExperienceResult(Status.NOT_SPECIFIED)
    result = _match_shape(folded)
    if result is None:
        return ExperienceResult(Status.UNPARSED, reason=UnparsedReason.UNRECOGNIZED)
    return result
