"""Salary parser tests. All strings are written by hand in the shapes seen on job boards."""

import json
import math
import random
import unicodedata
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from vnjobs import config
from vnjobs.normalize.salary import (
    MAX_PLAUSIBLE_MONTHLY_VND,
    MIN_PLAUSIBLE_MONTHLY_VND,
    Currency,
    Period,
    SalaryResult,
    Status,
    UnparsedReason,
    monthly_million_vnd,
    parse_salary,
)

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
M = 1_000_000


def month(low, high, currency="VND", status="ok"):
    return (low, high, currency, "month", status)


def per(period, low, high):
    return (low, high, "VND", period, "ok")


READABLE = [
    ("10.000.000 - 15.000.000 VND", month(10 * M, 15 * M)),
    ("500.000 - 1.000.000 VND", month(500_000, M)),
    ("15.000.000-20.000.000 VND", month(15 * M, 20 * M)),
    ("12.000.000 -20.000.000 VND", month(12 * M, 20 * M)),
    ("10000000 - 15000000 VND MONTH", month(10 * M, 15 * M)),
    ("18,000,000 - 25,000,000 VND", month(18 * M, 25 * M)),
    ("10.000.000 VND - 12.000.000 VND", month(10 * M, 12 * M)),
    ("10.000.000 VND", month(10 * M, 10 * M)),
    ("12.000.000 - 15.000.000", month(12 * M, 15 * M)),
    ("Từ 8.000.000 đến 15.000.000", month(8 * M, 15 * M)),
    ("13,000,000đ - 15,000,000đ", month(13 * M, 15 * M)),
    ("2.500.000 đồng/tháng", month(2_500_000, 2_500_000)),
    ("26 - 36 triệu", month(26 * M, 36 * M)),
    ("26 - 36 trieu", month(26 * M, 36 * M)),
    ("10-15 triệu", month(10 * M, 15 * M)),
    ("10 triệu - 30 triệu", month(10 * M, 30 * M)),
    ("7.5 - 9 triệu", month(7_500_000, 9 * M)),
    ("7,5 - 9 triệu", month(7_500_000, 9 * M)),
    ("7.1 triệu - 11.6 triệu", month(7_100_000, 11_600_000)),
    ("8.0 - 10.0 triệu", month(8 * M, 10 * M)),
    ("37.4 triệu", month(37_400_000, 37_400_000)),
    ("20 triệu", month(20 * M, 20 * M)),
    ("25 - 30 triêu VND", month(25 * M, 30 * M)),
    ("10 Tr - 20 Tr VND", month(10 * M, 20 * M)),
    ("14tr-18tr ₫/tháng", month(14 * M, 18 * M)),
    ("12 - 25M VND/month", month(12 * M, 25 * M)),
    ("500 nghìn - 2 triệu", month(500_000, 2 * M)),
    ("15 đến 35 triệu VND", month(15 * M, 35 * M)),
    ("9 -11 triệu/tháng", month(9 * M, 11 * M)),
    ("10 - 13 triệu VND/tháng", month(10 * M, 13 * M)),
    ("Từ 12 - 15 triệu VND", month(12 * M, 15 * M)),
    ("Từ 10 Triệu - Dưới 15 Triệu VNĐ / Tháng", month(10 * M, 15 * M)),
    ("Từ 10 tới < 15 tr", month(10 * M, 15 * M)),
    ("15 - 25 triệu VND++", month(15 * M, 25 * M)),
    ("10 - 15 triệu VND + Thưởng + Phụ cấp", month(10 * M, 15 * M)),
    ("7 - 8 triệu VND + PC + Hoa hồng + Thưởng", month(7 * M, 8 * M)),
    ("10 - 15 triệu VND + KPI", month(10 * M, 15 * M)),
    ("LC 7 - 9 triệu VND + Hoa Hồng", month(7 * M, 9 * M)),
    ("9-10 triệu lương cứng", month(9 * M, 10 * M)),
    ("cứng 5- 10 tr", month(5 * M, 10 * M)),
    ("cơ bản 8 đến 12 tr", month(8 * M, 12 * M)),
    ("Khởi điểm 12 - 15 triệu VND + Thưởng", month(12 * M, 15 * M)),
    ("Từ 10-15 triệu VND hoặc thỏa thuận", month(10 * M, 15 * M)),
    ("15.000.000 VND - 20.000.000 VND NET", month(15 * M, 20 * M)),
    ("4000 usd", month(4000, 4000, "USD")),
    ("800 - 900 usd", month(800, 900, "USD")),
    ("1,000 - 2,000 USD", month(1000, 2000, "USD")),
    ("1.500 - 2.000 USD", month(1500, 2000, "USD")),
    ("1.000 usd", month(1000, 1000, "USD")),
    ("1000-1500USD", month(1000, 1500, "USD")),
    ("500 USD - 1,000 USD", month(500, 1000, "USD")),
    ("$ 1,000-1,500 /tháng", month(1000, 1500, "USD")),
    ("1000 - 4000 nghìn/tuần", per("week", M, 4 * M)),
    ("1.5 - 3 triệu/tuần", per("week", 1_500_000, 3 * M)),
    ("30 nghìn/giờ", per("hour", 30_000, 30_000)),
    ("50 - 300 nghìn/ngày", per("day", 50_000, 300_000)),
    ("25,000 - 35,000 VND/giờ", per("hour", 25_000, 35_000)),
    (
        "100.000 - 180.000 đồng/giờ + Thưởng theo hiệu quả công việc.",
        per("hour", 100_000, 180_000),
    ),
]

ONE_SIDED = [
    ("Trên 9 triệu", month(9 * M, None)),
    ("tren 9 trieu", month(9 * M, None)),
    ("Từ 10 triệu", month(10 * M, None)),
    ("30 triệu trở lên", month(30 * M, None)),
    ("8,000,000 VND TRỞ LÊN", month(8 * M, None)),
    ("Từ 20 Triệu VNĐ trở lên / Tháng", month(20 * M, None)),
    ("Trên 500 USD", month(500, None, "USD")),
    ("Dưới 3 triệu", month(None, 3 * M)),
    ("Tới 20 triệu", month(None, 20 * M)),
    ("Upto 20 triệu VND", month(None, 20 * M)),
    ("Lên tới 15 triệu VND", month(None, 15 * M)),
    ("Thu nhập lên đến 20 triệu VND", month(None, 20 * M)),
    ("Lương Cứng lên đến 12.5 triệu VND + % Hoa Hồng", month(None, 12_500_000)),
    ("Tới $ 3,000 /tháng", month(None, 3000, "USD")),
    ("0 - 3.000.000 VND", month(None, 3 * M)),
    ("50.000.000 - 0 VND", month(50 * M, None)),
]

IMPLAUSIBLE = [
    ("30.000.000 - 300.000.000 VND", month(30 * M, 300 * M, status="implausible")),
    ("100.000.000 - 200.000.001 VND", month(100 * M, 200 * M + 1, status="implausible")),
    ("500.000 - 999.999 VND", month(500_000, M - 1, status="implausible")),
    ("20.000.000 - 15.000.000 VND", month(20 * M, 15 * M, status="implausible")),
    ("10 - 15 VND", month(10, 15, status="implausible")),
    ("500 - 1.000 VND", month(500, 1000, status="implausible")),
    ("Trên 250 triệu", month(250 * M, None, status="implausible")),
    ("Dưới 500.000 VND", month(None, 500_000, status="implausible")),
]

NO_AMOUNT = [
    (None, Status.NOT_DISCLOSED),
    ("", Status.NOT_DISCLOSED),
    ("   ", Status.NOT_DISCLOSED),
    ("0 VND", Status.NOT_DISCLOSED),
    ("0.0 triệu", Status.NOT_DISCLOSED),
    ("0 - 0 VND", Status.NOT_DISCLOSED),
    ("VND MONTH", Status.NOT_DISCLOSED),
    ("Đang cập nhật", Status.NOT_DISCLOSED),
    ("dang cap nhat", Status.NOT_DISCLOSED),
    ("You'll love it", Status.NOT_DISCLOSED),
    ("You’ll love it", Status.NOT_DISCLOSED),
    ("Thỏa thuận", Status.NEGOTIABLE),
    ("Thoả thuận", Status.NEGOTIABLE),
    ("THỎA THUẬN THEO NĂNG LỰC", Status.NEGOTIABLE),
    ("thoa thuan", Status.NEGOTIABLE),
    ("Thương lượng", Status.NEGOTIABLE),
    ("Cạnh tranh", Status.NEGOTIABLE),
    ("Negotiable", Status.NEGOTIABLE),
    ("Tùy Năng Lực", Status.NEGOTIABLE),
]

UNPARSED = [
    ("80 - 200", UnparsedReason.NO_UNIT),
    ("11.5 - 200", UnparsedReason.NO_UNIT),
    ("100", UnparsedReason.NO_UNIT),
    ("8-10", UnparsedReason.NO_UNIT),
    ("1,500 triệu - 1,800 triệu", UnparsedReason.AMBIGUOUS_NUMBER),
    ("1.000.000 triệu", UnparsedReason.AMBIGUOUS_NUMBER),
    ("7.5 VND", UnparsedReason.AMBIGUOUS_NUMBER),
    ("10.000,000 VND", UnparsedReason.AMBIGUOUS_NUMBER),
    ("13-16.000.000 VND", UnparsedReason.MIXED_SCALE),
    ("10 triệu - 15", UnparsedReason.MIXED_SCALE),
    ("900 - 1 triệu", UnparsedReason.REVERSED_RANGE),
    ("2000 - 1000 usd", UnparsedReason.REVERSED_RANGE),
    ("$ 13tr-17tr /tháng", UnparsedReason.CONFLICTING_UNITS),
    ("500 USD - 10 triệu VND", UnparsedReason.CONFLICTING_UNITS),
    ("$ 500 VND", UnparsedReason.CONFLICTING_UNITS),
    ("30 nghìn", UnparsedReason.NO_PERIOD),
    ("10 - 15 triệu phục vụ", UnparsedReason.UNRECOGNIZED),
    ("Upto $1800 x 14 tháng lương/năm + Thưởng", UnparsedReason.UNRECOGNIZED),
    ("Thu nhập lên đến 20 triệu Lương thỏa thuận", UnparsedReason.UNRECOGNIZED),
    ("Trên 10 - 15 triệu", UnparsedReason.UNRECOGNIZED),
    ("Từ 10 triệu trở xuống", UnparsedReason.UNRECOGNIZED),
    ("-5 triệu", UnparsedReason.UNRECOGNIZED),
    ("1 tỷ", UnparsedReason.UNRECOGNIZED),
    ("9" * 500 + " VND", UnparsedReason.UNRECOGNIZED),
]


@pytest.mark.parametrize(("text", "expected"), READABLE + ONE_SIDED + IMPLAUSIBLE)
def test_reads_amounts(text, expected):
    low, high, currency, period, status = expected

    result = parse_salary(text)

    assert (result.min, result.max, result.currency, result.period, result.status) == (
        low,
        high,
        currency,
        period,
        status,
    )
    assert result.is_one_sided == ((low is None) != (high is None))
    assert result.reason is None
    assert all(amount is None or type(amount) is int for amount in (result.min, result.max))


@pytest.mark.parametrize(("text", "status"), NO_AMOUNT)
def test_placeholders_have_no_amount(text, status):
    assert parse_salary(text) == SalaryResult(status)


@pytest.mark.parametrize("text", ["Thực tập", "Không Giới Hạn", "Hấp dẫn", "Lương cao"])
def test_text_without_digits_states_no_pay(text):
    assert parse_salary(text) == SalaryResult(Status.NOT_DISCLOSED)


def test_unknown_wording_about_negotiating_stays_unparsed():
    result = parse_salary("Lương thỏa thuận hấp dẫn khi gặp")
    assert result == SalaryResult(Status.UNPARSED, reason=UnparsedReason.UNRECOGNIZED)


@pytest.mark.parametrize(("text", "reason"), UNPARSED)
def test_uncertain_strings_are_unparsed_with_a_reason(text, reason):
    assert parse_salary(text) == SalaryResult(Status.UNPARSED, reason=reason)


@pytest.mark.parametrize(
    "text",
    [
        unicodedata.normalize("NFD", "Từ 12 - 15 triệu"),
        "Từ\u00a012\u00a0-\u00a015\u00a0triệu",
        "  từ 12 – 15   TRIỆU  ",
        "TỪ 12 — 15 TRIỆU.",
        "Tu 12\u200b - 15 trieu",
    ],
)
def test_spelling_variants_read_the_same(text):
    assert parse_salary(text) == parse_salary("Từ 12 - 15 triệu")
    assert parse_salary(text).min == 12 * M


def test_plausibility_bounds_are_inclusive():
    assert (MIN_PLAUSIBLE_MONTHLY_VND, MAX_PLAUSIBLE_MONTHLY_VND) == (M, 200 * M)
    assert parse_salary("1.000.000 - 200.000.000 VND").status is Status.OK


@pytest.mark.parametrize(
    ("text", "rate", "expected"),
    [
        ("12.000.000 - 18.000.000 VND", None, math.sqrt(216)),
        ("10.000.000 VND", None, 10.0),
        ("800 - 900 usd", None, None),
        ("800 - 900 usd", 25_000, math.sqrt(20 * 22.5)),
        ("Trên 9 triệu", None, None),
        ("1000 - 4000 nghìn/tuần", None, None),
        ("30.000.000 - 300.000.000 VND", None, None),
        ("Thỏa thuận", 25_000, None),
    ],
)
def test_monthly_million_vnd(text, rate, expected):
    result = monthly_million_vnd(parse_salary(text), usd_to_vnd=rate)

    assert result == (None if expected is None else pytest.approx(expected))


def test_result_cannot_be_changed():
    with pytest.raises(FrozenInstanceError):
        parse_salary("20 triệu").min = 0


def test_random_input_never_raises_and_is_deterministic():
    rng = random.Random(20261223)
    pieces = list("0123456789.,-+$<%/ ") + [
        "triệu",
        "tr",
        "nghìn",
        "k",
        "usd",
        "VND",
        "đ",
        "Từ",
        "Trên",
        "đến",
        "tháng",
        "trở lên",
        "thưởng",
        "\u00a0",
        "\n",
        "é",
    ]
    for _ in range(5000):
        text = "".join(rng.choice(pieces) for _ in range(rng.randint(0, 14)))

        result = parse_salary(text)

        assert result == parse_salary(text)
        assert result.status in set(Status)
        assert (result.reason is not None) == (result.status is Status.UNPARSED)
        if result.min is not None and result.max is not None and result.status is Status.OK:
            assert 0 < result.min <= result.max
        monthly_million_vnd(result, usd_to_vnd=25_000)


def _kept_postings():
    lines = (FIXTURE_DIR / "tinix.jsonl").read_text(encoding="utf-8").splitlines()
    raw = {row["id"]: row["salary"] for row in map(json.loads, filter(str.strip, lines))}
    expected = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))
    return [
        pytest.param(raw[posting["id"]], posting, id=str(posting["id"]))
        for posting in expected["postings"]
        if posting["kept"]
    ]


@pytest.mark.parametrize(("text", "posting"), _kept_postings())
def test_matches_fixture_answers(text, posting):
    result = parse_salary(text)

    assert {
        "min": result.min,
        "max": result.max,
        "currency": result.currency,
        "period": result.period,
        "is_one_sided": result.is_one_sided,
        "status": result.status,
    } == posting["salary"]
    monthly = monthly_million_vnd(result, usd_to_vnd=config.USD_TO_VND)
    if posting["monthly_million_vnd"] is None:
        assert monthly is None
    else:
        assert monthly == pytest.approx(posting["monthly_million_vnd"], abs=0.001)


def test_constant_sets():
    assert {s.value for s in Status} == {
        "ok",
        "not_disclosed",
        "negotiable",
        "implausible",
        "unparsed",
    }
    assert {c.value for c in Currency} == {"VND", "USD"}
    assert {p.value for p in Period} == {"month", "week", "day", "hour"}
