"""Hand-worked examples for the source shift analysis; the warehouse is never needed."""

import csv
import json
import re
import sys

import numpy as np
import pandas as pd
import pytest

from vnjobs import config

sys.path.insert(0, str(config.PROJECT_ROOT))

from analysis import a_leave_one_out as leave  # noqa: E402
from analysis import a_source_shift as shift  # noqa: E402
from analysis import common  # noqa: E402

REPORT = config.PROJECT_ROOT / "reports" / "source_shift.md"
EXAMPLE = re.compile(r"<!-- example -->.*?<!-- /example -->", re.DOTALL)


def test_the_example_of_the_report_splits_five_points_into_four_and_one():
    # Year one: 90 postings at 1% and 10 at 11%. Year two: 50 at 2% and 50 at 12%.
    result = shift.decompose([0.9, 1.1], [90, 10], [1, 6], [50, 50])

    assert result["total"] == pytest.approx(0.05)
    assert result["composition"] == pytest.approx(0.04)
    assert result["within"] == pytest.approx([0.007, 0.003])
    assert result["interaction"] == pytest.approx(0.0)


@pytest.mark.parametrize("method", shift.METHODS)
def test_the_parts_add_up_to_the_total_for_every_formula(method):
    rng = np.random.default_rng(1)
    n0, n1 = rng.integers(1, 1000, (2, 50, 3))
    k0, k1 = rng.integers(0, n0 + 1), rng.integers(0, n1 + 1)

    result = shift.decompose(k0, n0, k1, n1, method)
    parts = result["composition"] + result["within"].sum(axis=-1) + result["interaction"]

    assert parts == pytest.approx(result["total"])
    assert result["total"] == pytest.approx(k1.sum(1) / n1.sum(1) - k0.sum(1) / n0.sum(1))
    if method == "symmetric":
        assert np.abs(result["interaction"]).max() < 1e-12


def test_a_source_that_appears_counts_only_as_composition():
    result = shift.decompose([1, 0], [100, 0], [1, 5], [50, 50])

    assert result["within"][1] == 0
    assert result["composition"] + result["within"].sum() == pytest.approx(result["total"])


def test_an_unknown_formula_is_refused():
    with pytest.raises(ValueError, match="unknown method"):
        shift.decompose([1], [2], [1], [2], "other")


def test_postings_without_a_company_are_their_own_cluster():
    company = pd.Series(["x", None, "x", None])

    codes = common.cluster_codes(company, pd.Series([1, 2, 3, 4]))

    assert codes[0] == codes[2]
    assert len(set(codes)) == 3


def test_company_counts_and_merged_groups():
    postings = pd.DataFrame(
        {
            "id": [1, 2, 3],
            "year": [2022, 2022, 2026],
            "source_group": ["A", "B", "C"],
            "is_data_ai": [True, False, True],
            "company_key": ["x", "x", None],
        }
    )

    point = shift.company_counts(postings).sum(axis=0)
    merged = shift.merged(point[0], (("A", "B"), ("C",)))

    assert merged.tolist() == [[2, 1], [0, 0]]
    assert point[4].tolist() == [[0, 0], [0, 0], [1, 1]]


def test_bootstrap_draws_every_cluster_on_average_and_repeats_itself():
    first = list(common.bootstrap_weights(5, 3))

    assert all(w.sum() == 5 for w in first)
    assert np.array_equal(first, list(common.bootstrap_weights(5, 3)))


def test_weighted_median_equals_the_median_of_the_repeated_values():
    values = np.array([1.0, 2.0, 5.0, 9.0])
    for weights in ([1, 1, 1, 1], [3, 0, 1, 0], [0, 2, 0, 3], [5, 1, 1, 1]):
        expected = np.median(np.repeat(values, weights))
        assert leave.weighted_median(values, np.array(weights)) == expected


def test_the_median_of_companies_skips_missing_values():
    cluster = np.array([0, 0, 1, 2])
    values = np.array([10.0, 10.0, 30.0, np.nan])

    median = leave.median_statistic(cluster, values, np.ones(4, dtype=bool))

    assert median(np.array([1, 1, 1])) == 10.0
    assert median(np.array([0, 3, 0])) == 30.0


@pytest.mark.parametrize(
    ("low", "high", "n", "verdict"),
    [
        (0.1, 0.2, 30, leave.UP),
        (-0.2, -0.1, 30, leave.DOWN),
        (0.0, 0.2, 30, leave.UNSURE),
        (0.1, 0.2, 29, leave.TOO_FEW),
    ],
)
def test_a_direction_needs_an_interval_away_from_zero_and_thirty_postings(low, high, n, verdict):
    assert leave.direction(low, high, n) == verdict


def test_orderings_are_compared_by_order_then_by_members():
    assert leave.compare_order(["a", "b"], ["a", "b"]) == "giữ nguyên"
    assert leave.compare_order(["a", "b"], ["b", "a"]) == "cùng nhóm, khác thứ tự"
    assert leave.compare_order(["a", "b"], ["a", "c"]) == "khác thành phần"
    assert leave.compare_order(["a", "b"], []) == leave.TOO_FEW


def rows_of(name: str) -> list[dict]:
    with (config.RESULTS_DIR / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_the_saved_decomposition_adds_up():
    cells = {}
    for row in rows_of("a_a2_decomposition.csv"):
        key = (row["grouping"], row["end_year"], row["method"])
        if row["source_group"] == "all":
            cells.setdefault(key, {})[row["component"]] = float(row["per_10k"])

    assert cells
    for parts in cells.values():
        total = parts.pop("total")
        assert sum(parts.values()) == pytest.approx(total, abs=1e-4)


def vietnamese(value: float, digits: int) -> str:
    text = f"{abs(value):,.{digits}f}"
    return text.translate(str.maketrans(",.", ".,"))


def test_the_main_table_shows_the_saved_decomposition():
    saved = {
        (r["end_year"], r["component"], r["source_group"]): r
        for r in rows_of("a_a2_decomposition.csv")
        if r["grouping"] == "abc" and r["method"] == "symmetric"
    }
    report = REPORT.read_text(encoding="utf-8")

    for end in ("2025", "2026"):
        line = next(x for x in report.splitlines() if x.startswith(f"| 2022–{end} |"))
        for component in ("total", "composition", "within"):
            row = saved[end, component, "all"]
            low, high = (vietnamese(float(row[key]), 1) for key in ("ci_low", "ci_high"))
            assert f"{vietnamese(float(row['per_10k']), 1)} ({low}–{high})" in line


def printable(value, found: set[str]) -> None:
    """Every way the report may print the numbers of a result file."""
    if isinstance(value, dict):
        for item in value.values():
            printable(item, found)
    elif isinstance(value, list):
        for item in value:
            printable(item, found)
    elif value not in (None, "") and not isinstance(value, bool):
        try:
            number = float(value)
        except ValueError:
            return
        scales = (1, 100) if abs(number) <= 1 else (1,)
        for scale in scales:
            found.update(vietnamese(number * scale, digits) for digits in (0, 1, 2, 3))


def test_every_number_in_the_report_comes_from_the_result_files():
    found: set[str] = set()
    for path in sorted(config.RESULTS_DIR.glob("a_*.csv")):
        printable(rows_of(path.name), found)
    for name in ("a_a2_setup.json", "eval_test.json"):
        printable(json.loads((config.RESULTS_DIR / name).read_text(encoding="utf-8")), found)
    # Years, the confidence level, the rate unit, the reporting minimum, and the two salary
    # wordings quoted to describe the groups.
    fixed = {"2022", "2023", "2024", "2025", "2026", "95", "10.000", "30"}
    text = EXAMPLE.sub("", REPORT.read_text(encoding="utf-8"))
    text = re.sub(r"`[^`]*`", "", text)

    printed = set(re.findall(r"(?<![\w.,])\d+(?:\.\d{3})*(?:,\d+)?(?![\w]|[.,]\d)", text))

    assert printed, "the report holds no figures"
    assert printed - fixed <= found, sorted(printed - fixed - found)
