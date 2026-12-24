import json
import unicodedata
from pathlib import Path

import pytest

from vnjobs.normalize.experience import (
    ExperienceResult,
    Status,
    UnparsedReason,
    parse_experience,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    ("text", "low", "high"),
    [
        ("1 năm", 1, 1),
        ("10 Năm", 10, 10),
        ("0,5 năm", 0.5, 0.5),
        ("Dưới 1 năm", 0, 1),
        ("< 1 năm", 0, 1),
        ("Lên đến 3 Năm", 0, 3),
        ("Tối đa 2 năm", 0, 2),
        ("Trên 3 năm", 3, None),
        ("Hơn 5 năm", 5, None),
        ("Hơn 10 năm kinh nghiệm", 10, None),
        ("từ 3 năm", 3, None),
        ("Ít nhất 2 năm", 2, None),
        ("2 năm trở lên", 2, None),
        ("0 - 1 năm kinh nghiệm", 0, 1),
        ("2 - 5 Năm", 2, 5),
        ("2-3 năm", 2, 3),
        ("1 – 2 năm", 1, 2),
        ("Từ 2-3 năm kinh nghiệm", 2, 3),
        ("Từ 0 - 1 năm", 0, 1),
        ("05 - 10 năm", 5, 10),
        ("0,25 - 3 năm", 0.25, 3),
        ("1,5 - 2 năm", 1.5, 2),
        ("1 - 1 Năm", 1, 1),
        ("6 tháng", 0.5, 0.5),
        ("18 tháng", 1.5, 1.5),
        ("Dưới 6 tháng", 0, 0.5),
        ("6 tháng - 1 năm", 0.5, 1),
        ("3 nam", 3, 3),
    ],
)
def test_reads_year_ranges(text: str, low: float | None, high: float | None) -> None:
    assert parse_experience(text) == ExperienceResult(Status.OK, low, high)


@pytest.mark.parametrize("text", ["Không", "không yêu cầu", "KHONG", "Không yêu cầu kinh nghiệm"])
def test_no_requirement_is_zero_years(text: str) -> None:
    assert parse_experience(text) == ExperienceResult(Status.NOT_REQUIRED, 0, 0)


@pytest.mark.parametrize("text", [None, "", "   ", "Yêu cầu ứng viên có kinh nghiệm"])
def test_unstated_years_stay_empty(text: str | None) -> None:
    assert parse_experience(text) == ExperienceResult(Status.NOT_SPECIFIED)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("nhiều năm", UnparsedReason.UNRECOGNIZED),
        ("2 năm quản lý, 5 năm bán hàng", UnparsedReason.UNRECOGNIZED),
        ("3", UnparsedReason.UNRECOGNIZED),
        ("@@@", UnparsedReason.UNRECOGNIZED),
        ("x" * 500, UnparsedReason.UNRECOGNIZED),
        ("5 - 2 năm", UnparsedReason.REVERSED_RANGE),
        ("200 năm", UnparsedReason.IMPLAUSIBLE),
    ],
)
def test_unreadable_text_says_why(text: str, reason: UnparsedReason) -> None:
    assert parse_experience(text) == ExperienceResult(Status.UNPARSED, reason=reason)


def test_decomposed_unicode_reads_the_same() -> None:
    text = "Dưới 1 năm"
    assert parse_experience(unicodedata.normalize("NFD", text)) == parse_experience(text)


def test_matches_every_fixture_posting() -> None:
    expected = json.loads((FIXTURES / "expected.json").read_text(encoding="utf-8"))
    lines = (FIXTURES / "tinix.jsonl").read_text(encoding="utf-8").splitlines()
    postings = {row["id"]: row for row in map(json.loads, lines)}
    checked = 0
    for posting in expected["postings"]:
        if not posting["kept"]:
            continue
        result = parse_experience(postings[posting["id"]]["experience_level"])
        assert {"min": result.min, "max": result.max} == posting["experience"], posting["id"]
        checked += 1
    assert checked > 40
