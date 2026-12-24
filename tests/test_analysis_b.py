"""Hand-made examples for the whole-market analyses, and the notes checked against the saved files.

The warehouse is never needed.
"""

import csv
import json
import re
import sys
from functools import lru_cache

import duckdb
import numpy as np
import pandas as pd
import pytest

from vnjobs import config

sys.path.insert(0, str(config.PROJECT_ROOT))

from analysis import b_common as bc  # noqa: E402
from analysis import b_entry as entry  # noqa: E402
from analysis import b_provinces as provinces  # noqa: E402
from analysis import b_salary as salary  # noqa: E402

NOTES = config.RESULTS_DIR / "notes_market.md"
CI = ("ci_low", "ci_high")


# --- Hand-made examples -------------------------------------------------------


def postings(n: int, **columns) -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "id": range(n),
            "year": 2022,
            "company_key": [f"c{i}" for i in range(n)],
            "title_group": [f"t{i}" for i in range(n)],
            "repost_count": 1,
            "has_comparable_salary": True,
            "geometric": 10.0,
        }
    )
    return bc.prepare(frame.assign(**columns))


def resampler_for(frame: pd.DataFrame) -> bc.Resampler:
    return bc.Resampler(int(frame["cluster"].max()) + 1, replicates=200)


@pytest.mark.parametrize("q", [0.25, 0.5, 0.75])
def test_quantile_of_counts_equals_the_quantile_of_the_expanded_list(q):
    levels = np.array([5.0, 8.0, 10.0, 12.0])
    counts = np.array([3, 0, 4, 2])

    assert bc.quantile(counts, levels, q) == pytest.approx(
        np.quantile(np.repeat(levels, counts), q)
    )


def test_trimmed_mean_cuts_both_ends():
    values = np.array([1.0, 10.0, 100.0])

    assert bc.trimmed_mean(np.array([1, 8, 1]), values, 0.1) == pytest.approx(10.0)
    assert bc.trimmed_mean(np.array([1, 8, 1]), values, 0.0) == pytest.approx(18.1)
    assert np.isnan(bc.trimmed_mean(np.array([0, 0, 0]), values))


def test_each_way_of_counting_weights_the_postings():
    frame = postings(
        4,
        year=[2022, 2022, 2023, 2023],
        title_group=["same", "same", "same", "other"],
        repost_count=[3, 1, 1, 1],
    )

    # A title seen again in a later year still counts in that year.
    assert frame.w_one_per_company_title.tolist() == [1, 0, 1, 1]
    assert frame.w_with_reposts.tolist() == [3, 1, 1, 1]


def test_the_largest_one_percent_of_companies_is_left_out():
    frame = postings(120, company_key=["big"] * 20 + [f"c{i}" for i in range(99)] + [None])

    assert frame.w_drop_top_1pct.tolist()[:20] == [0] * 20
    # 100 named companies, so one is left out; a missing company is never "large".
    assert frame.w_drop_top_1pct.sum() == 100


def test_resampling_moves_whole_companies():
    frame = postings(60, company_key=["big"] * 30 + [f"c{i}" for i in range(30)])
    flag = [True] * 30 + [False] * 30

    found = bc.share(resampler_for(frame), frame, flag, np.ones(60, bool), "w_all")

    low, high = bc.interval(found.draws)
    assert found.value == 0.5
    # One company holds half the postings, so the share swings far more than 30 in 60 would.
    assert low == 0.0
    assert high > 0.7


def test_holding_the_mix_fixed_removes_a_change_that_is_only_mix():
    years = np.repeat(bc.YEARS, 100)
    senior = np.concatenate([np.arange(100) < k for k in (40, 40, 40, 60)])
    frame = postings(
        400,
        year=years,
        experience_band=np.where(senior, "senior", "junior"),
        geometric=np.where(senior, 20.0, 10.0),
    )

    cell = salary.shared_cells(frame, ["experience_band"])
    found, coverage = salary.standardised(resampler_for(frame), frame, cell, "w_all")

    assert coverage == 1.0
    assert found[2025][0] == pytest.approx(found[2022][0])


@pytest.mark.parametrize(
    ("change", "low", "high", "expected"),
    [
        (-2.3, -6.8, -1.0, salary.STABLE),
        (8.0, 1.0, 12.0, "tăng"),
        (-8.0, -9.0, -1.0, "giảm"),
        (4.0, -1.0, 9.0, "chưa đủ bằng chứng"),
    ],
)
def test_a_small_change_is_not_given_a_direction(change, low, high, expected):
    assert salary.reading(change, low, high) == expected


def test_a_posting_in_two_provinces_counts_half_in_each():
    frame = postings(3)
    rows = pd.DataFrame(
        {
            "province": [provinces.HCM, provinces.HANOI, provinces.HCM, provinces.UNKNOWN],
            "weight": [0.5, 0.5, 1.0, 1.0],
            "cluster": frame.cluster.to_numpy()[[0, 0, 1, 2]],
            "w_all": 1.0,
        }
    )
    resampler = resampler_for(frame)

    every = provinces.shares_of(resampler, rows, "w_all", "all_postings")
    known = provinces.shares_of(resampler, rows, "w_all", "known_place")

    assert every[provinces.HCM].value == pytest.approx(0.5)
    assert every[provinces.TWO_CITIES].value == pytest.approx(2 / 3)
    assert known[provinces.HCM].value == pytest.approx(0.75)


def test_the_one_year_share_is_counted_among_the_postings_whose_text_was_read(
    tmp_path, monkeypatch
):
    warehouse = tmp_path / "made-up.duckdb"
    with duckdb.connect(str(warehouse)) as connection:
        connection.execute(
            """
            create table fact_postings as
            select * from (values
                (2022, 'A', '1 năm', false, true, true),
                (2022, 'A', '1 năm', false, false, false),
                -- A range such as "1 - 2 năm": the text is never read.
                (2022, 'A', '1 năm', false, false, null),
                (2022, 'A', '2 năm', false, false, null)
            ) as made_up(
                year, source_group, experience_band, entry_from_experience, is_entry_level,
                entry_from_text
            )
            """
        )
    monkeypatch.setenv(config.WAREHOUSE_ENV_VAR, str(warehouse))

    for row in entry.source_rows():
        assert (row["n"], row["n_one_year"], row["one_year_open"]) == (4, 2, 1)
        assert row["one_year_open_share"] == pytest.approx(0.5)


@pytest.mark.parametrize("path", [config.RESULTS_DIR / "b_b3_entry_by_source.csv",
                                  config.PUBLISHED_DIR / "market_entry_by_source.csv"])  # fmt: skip
def test_the_saved_one_year_share_equals_open_over_read(path):
    frame = pd.read_csv(path, encoding="utf-8")

    assert frame["one_year_open_share"].tolist() == pytest.approx(
        (frame["one_year_open"] / frame["n_one_year"]).tolist(), abs=1e-6
    )


# --- The notes against the saved results --------------------------------------


@lru_cache
def rows_of(name: str) -> tuple[dict, ...]:
    with (config.RESULTS_DIR / f"{name}.csv").open(encoding="utf-8", newline="") as handle:
        return tuple(csv.DictReader(handle))


def one(name: str, **where) -> dict:
    found = [r for r in rows_of(name) if all(r[k] == str(v) for k, v in where.items())]
    assert len(found) == 1, (name, where, len(found))
    return found[0]


def vn(value, digits: int = 1) -> str:
    text = f"{float(value):,.{digits}f}".translate(str.maketrans(",.", ".,"))
    return text.replace("-", "−")


def pc(value, digits: int = 1) -> str:
    return vn(float(value) * 100, digits)


def signed(value, digits: int = 1) -> str:
    text = vn(value, digits)
    return text if text.startswith("−") or float(text.replace(",", ".")) == 0 else "+" + text


def span(low, high, digits: int = 1, scale: float = 1) -> str:
    return f"({vn(float(low) * scale, digits)} đến {vn(float(high) * scale, digits)})"


def limits(low, high, digits: int = 2) -> str:
    return f"({vn(low, digits)}–{vn(high, digits)})"


def table(header_start: str) -> list[list[str]]:
    """Body rows of the table whose header begins with the given text."""
    lines = NOTES.read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(header_start)]
    assert len(starts) == 1, header_start
    rows = []
    for line in lines[starts[0] + 2 :]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


def test_the_salary_year_table_matches():
    rows = table("| Năm | Số tin có lương |")
    assert [r[0] for r in rows] == [str(y) for y in bc.YEARS]
    for cells in rows:

        def get(measure, year=cells[0]):
            return one("b_b1_salary_year", scenario="all", measure=measure, year=year)

        median = get("median_geometric")
        quarters = [get(f"p{q}_geometric")["nominal"] for q in (25, 75)]
        assert cells[1:] == [
            vn(median["n"], 0),
            f"{vn(median['nominal'], 2)} {limits(median['nominal_low'], median['nominal_high'])}",
            f"{vn(quarters[0], 2)}–{vn(quarters[1], 2)}",
            vn(median["real"], 2),
            vn(get("median_arithmetic")["nominal"], 2),
            vn(get("trimmed_mean_geometric")["nominal"], 2),
        ]


def test_the_salary_change_table_matches():
    measures = ("median_geometric", "median_arithmetic", "trimmed_mean_geometric")
    for cells, measure in zip(table("| Cách đo |"), measures, strict=True):
        row = one("b_b1_changes", scenario="all", measure=measure)
        assert cells[1:] == [
            f"{signed(row[f'{kind}_change_pct'])}% {span(row[f'{kind}_low'], row[f'{kind}_high'])}"
            for kind in ("nominal", "real")
        ]


def test_the_composition_table_matches():
    held = ("none", "experience", "industry", "industry_experience")
    for cells, name in zip(table("| Giữ cố định |"), held, strict=True):
        row = one("b_b1_composition", held_fixed=name)
        assert cells[1] == (
            f"{signed(row['real_change_pct'])}% {span(row['real_low'], row['real_high'])}"
        )


def test_the_band_change_table_matches():
    rows = table("| Kinh nghiệm | Trung vị 2022 → 2025 |")
    for cells, band in zip(rows, bc.BANDS[1:], strict=True):
        median, mean = (
            one("b_b1_band_changes", scenario="all", experience_band=band, measure=measure)
            for measure in ("median", "trimmed_mean")
        )
        assert cells == [
            band,
            f"{vn(median['value_2022'], 2)} → {vn(median['value_2025'], 2)}",
            *(
                f"{signed(r['real_change_pct'])}% {span(r['real_low'], r['real_high'])}"
                for r in (median, mean)
            ),
        ]


def test_the_status_table_matches():
    statuses = ("ok", "not_disclosed", "implausible")
    for cells, status in zip(table("| Trạng thái |"), statuses, strict=True):
        row = one("b_b2_salary_status_changes", scenario="all", status=status)
        assert cells[1:] == [
            pc(row["value_2022"]) + "%",
            pc(row["value_2025"]) + "%",
            f"{signed(float(row['difference']) * 100)} "
            f"{span(row['ci_low'], row['ci_high'], scale=100)}",
        ]


def test_the_experience_table_matches():
    rows = table("| Kinh nghiệm | 2022 |")
    for cells, band in zip(rows, bc.BANDS[1:], strict=True):
        found = [
            one(
                "b_b2_salary_groups",
                scenario="all",
                dimension="experience",
                group=band,
                year=year,
            )
            for year in bc.YEARS
        ]
        assert cells == [band] + [f"{vn(r['median'], 2)} (n = {vn(r['n'], 0)})" for r in found]


def test_the_industry_table_matches_and_is_in_order():
    rows = table("| Ngành, 2025 |")
    medians = []
    for industry, n, median in rows:
        row = one(
            "b_b2_salary_groups",
            scenario="all",
            dimension="industry",
            group=industry,
            year=2025,
        )
        assert [n, median] == [
            vn(row["n"], 0),
            f"{vn(row['median'], 2)} {limits(row['ci_low'], row['ci_high'])}",
        ]
        medians.append(float(row["median"]))
    assert medians == sorted(medians, reverse=True)
    assert len(rows) == 12


def test_the_newcomer_year_table_matches():
    for cells in table("| Năm | Số tin | Chỉ ô"):

        def get(measure, year=cells[0]):
            return one("b_b3_entry_year", scenario="all", measure=measure, period=year)

        full = get("full")
        assert cells[1:] == [
            vn(full["n"], 0),
            pc(get("experience_field")["share"]) + "%",
            pc(get("field_title_job_type")["share"]) + "%",
            f"{pc(full['share'])}% {limits(*(float(full[k]) * 100 for k in CI), digits=1)}",
        ]


def test_the_newcomer_industry_table_matches():
    rows = table("| Ngành | Tỷ lệ tin trong ngành")
    for industry, inside, part, pay, gap in rows:
        share = one("b_b3_entry_industry", scenario="all", industry_group=industry, period=2025)
        row = one("b_b3_entry_salary", scenario="all", industry_group=industry, year=2025)
        assert [inside, part, pay, gap] == [
            f"{pc(share['share'])}% {limits(*(float(share[k]) * 100 for k in CI), digits=1)}",
            pc(share["share_of_entry_postings"]) + "%",
            f"{vn(row['median_entry'], 2)} / {vn(row['median_other'], 2)}",
            f"{vn(row['difference'], 2)} {span(row['ci_low'], row['ci_high'], 2)}",
        ]
    assert len(rows) == 12
    lower = [
        r
        for r in rows_of("b_b3_entry_salary")
        if r["scenario"] == "all"
        and r["year"] == "2025"
        and r["industry_group"] != "Tất cả"
        and float(r["ci_high"]) < 0
    ]
    assert len(lower) == 10


def test_the_province_year_table_matches():
    for cells in table("| Năm | TP. Hồ Chí Minh"):

        def get(province, denominator="all_postings", year=cells[0]):
            return one(
                "b_b4_province_shares",
                scenario="all",
                denominator=denominator,
                period=year,
                province=province,
            )

        shares = [
            get(provinces.HCM),
            get(provinces.HANOI),
            get(provinces.TWO_CITIES),
            get(provinces.TWO_CITIES, "known_place"),
            get(provinces.UNKNOWN),
        ]
        assert cells[1:] == [pc(r["share"]) + "%" for r in shares] + [vn(shares[0]["n"], 0)]


def test_the_province_salary_table_matches():
    for province, n, median in table("| Tỉnh |"):
        row = one("b_b4_province_salary", scenario="all", period=2025, province=province)
        assert [n, median] == [
            vn(row["n"], 0),
            f"{vn(row['median'], 2)} {limits(row['ci_low'], row['ci_high'])}",
        ]


def test_the_headline_findings_quote_the_right_rows():
    text = NOTES.read_text(encoding="utf-8")
    head = text[text.index("## Năm điều") : text.index("## B1")]
    change = one("b_b1_changes", scenario="all", measure="median_geometric")
    arithmetic = one("b_b1_changes", scenario="all", measure="median_arithmetic")
    bands = [
        one(
            "b_b2_salary_groups",
            scenario="all",
            dimension="experience",
            group=band,
            year=2025,
        )
        for band in ("1 năm", "5 năm trở lên")
    ]
    entry = one("b_b3_entry_year", scenario="all", measure="full", period=2025)
    pay = one("b_b3_entry_salary", scenario="all", industry_group="Tất cả", year=2025)

    for expected in (
        f"từ {vn(change['value_2022'], 2)} lên {vn(change['value_2025'], 2)}",
        f"tăng {vn(change['nominal_change_pct'])}%",
        f"đổi {signed(change['real_change_pct'])}%",
        f"cho {signed(arithmetic['real_change_pct'])}%",
        f"trung vị là {vn(bands[0]['median'], 2)} ở tin đòi 1 năm và {vn(bands[1]['median'], 2)}",
        f"{pc(entry['share'])}% tin nhận người mới",
        f"{vn(pay['median_entry'], 2)} so với {vn(pay['median_other'], 2)}",
    ):
        assert expected in head


def test_every_number_in_the_notes_comes_from_the_result_files():
    found: set[str] = set()

    def add(value):
        try:
            number = abs(float(value))
        except (TypeError, ValueError):
            return
        for scale in (1, 100) if number <= 1 else (1,):
            found.update(vn(number * scale, digits) for digits in (0, 1, 2, 3))

    for path in config.RESULTS_DIR.glob("b_*.csv"):
        for row in rows_of(path.stem):
            for value in row.values():
                add(value)
    evaluation = json.loads((config.RESULTS_DIR / "eval_test.json").read_text("utf-8"))
    salary_test = evaluation["tasks"]["salary"]
    for key in ("correct", "n", "weighted"):
        add(salary_test[key])
    add(next(v for v in evaluation["verdicts"] if v["task"] == "salary")["threshold"])
    # Years, the reporting minimum, the confidence level, the experience bands, the trim,
    # the 34 provinces, and the counts of industries and provinces.
    fixed = {"1", "2", "3", "4", "5", "10", "12", "30", "32", "34", "95"}
    fixed |= {str(year) for year in (*bc.YEARS, 2026)}
    paid_provinces = [
        r
        for r in rows_of("b_b4_province_salary")
        if r["scenario"] == "all" and r["province"] != provinces.UNKNOWN
    ]
    assert len(paid_provinces) == 32

    text = re.sub(r"```.*?```|`[^`]*`", "", NOTES.read_text(encoding="utf-8"), flags=re.DOTALL)
    printed = set(re.findall(r"(?<![\w.,])\d+(?:\.\d{3})*(?:,\d+)?(?![\w]|[.,]\d)", text))

    assert printed, "the notes hold no figures"
    assert printed - fixed <= found, sorted(printed - fixed - found)


def test_the_notes_stay_short():
    words = [w for w in NOTES.read_text(encoding="utf-8").split() if re.search(r"\w", w)]

    assert len(words) <= 2600
