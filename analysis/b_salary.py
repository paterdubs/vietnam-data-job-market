"""B1 and B2: salary by year, by experience and by industry, and how often it can be read.

``python -m analysis.b_salary``
"""

import numpy as np
import pandas as pd

from analysis import b_common as bc
from analysis import common
from vnjobs import config

# name -> (salary column, statistic)
MEASURES = {
    "median_geometric": ("geometric", "median"),
    "p25_geometric": ("geometric", "p25"),
    "p75_geometric": ("geometric", "p75"),
    "median_arithmetic": ("arithmetic", "median"),
    "trimmed_mean_geometric": ("geometric", "trimmed_mean"),
    "mean_geometric": ("geometric", "mean"),
}
STABLE = "gần như không đổi"
# A change of real salary smaller than this is read as "about the same", whatever its sign.
STABLE_PCT = 3.0

ADJUSTMENTS = {
    "none": [],
    "experience": ["experience_band"],
    "industry": ["industry_group"],
    "industry_experience": ["industry_group", "experience_band"],
}
STATUSES = ("ok", "not_disclosed", "implausible")


def price_index() -> list[dict]:
    with common.connect() as connection:
        frame = connection.execute(
            "select year, inflation_rate_pct, price_index from dim_year"
            " where price_index is not null order by year"
        ).df()
    return frame.to_dict("records")


def scaled(values, factor: float):
    return None if values is None else values * factor


def year_rows(resampler, frame: pd.DataFrame, index: dict[int, float]) -> tuple[list, list]:
    """Each measure per year, and its change from the first to the last year."""
    yearly, changes = [], []
    for scenario in bc.SCENARIOS:
        cells = {
            (year, column): bc.salaries(
                resampler, frame, column, frame.year == year, f"w_{scenario}"
            )
            for year in bc.YEARS
            for column in ("geometric", "arithmetic")
        }
        for measure, (column, statistic) in MEASURES.items():
            found = {year: cells[year, column].statistic(statistic) for year in bc.YEARS}
            for year, (value, draws) in found.items():
                low, high = bc.interval(draws)
                factor = 100 / index[year]
                yearly.append(
                    {
                        "scenario": scenario,
                        "measure": measure,
                        "year": year,
                        "n": cells[year, column].n,
                        "nominal": value,
                        "nominal_low": low,
                        "nominal_high": high,
                        "real": value * factor,
                        "real_low": scaled(low, factor),
                        "real_high": scaled(high, factor),
                    }
                )
            sizes = (cells[bc.FIRST, column].n, cells[bc.LAST, column].n)
            changes.append(
                {"scenario": scenario, "measure": measure}
                | change_fields(found[bc.FIRST], found[bc.LAST], index[bc.LAST], sizes)
            )
    return yearly, changes


def change_fields(start: tuple, end: tuple, price: float, sizes: tuple[int, int]) -> dict:
    """Percent change, nominal and in 2022 prices, between two (value, replicates) pairs."""
    nominal = 100 * (end[0] / start[0] - 1)
    nominal_draws = 100 * (end[1] / start[1] - 1)
    real = 100 * (end[0] / start[0] * 100 / price - 1)
    real_draws = 100 * (end[1] / start[1] * 100 / price - 1)
    nominal_low, nominal_high = bc.interval(nominal_draws)
    real_low, real_high = bc.interval(real_draws)
    return {
        "value_2022": start[0],
        "value_2025": end[0],
        "n_2022": sizes[0],
        "n_2025": sizes[1],
        "nominal_change_pct": nominal,
        "nominal_low": nominal_low,
        "nominal_high": nominal_high,
        "real_change_pct": real,
        "real_low": real_low,
        "real_high": real_high,
        "real_reading": reading(real, real_low, real_high),
    }


def reading(change_pct: float, low: float, high: float) -> str:
    """How a change of real salary is worded: size first, then whether the interval has zero."""
    if abs(change_pct) < STABLE_PCT:
        return STABLE
    if low > 0:
        return "tăng"
    return "giảm" if high < 0 else "chưa đủ bằng chứng"


def band_change_rows(resampler, frame: pd.DataFrame, index: dict[int, float]) -> list[dict]:
    """Change of the median inside each experience band, to see whether the bands agree."""
    rows = []
    for scenario in bc.SCENARIOS:
        for band in bc.BANDS:
            sides = []
            for year in (bc.FIRST, bc.LAST):
                member = (frame.year == year) & (frame.experience_band == band)
                paid = member & frame.has_comparable_salary & (frame[f"w_{scenario}"] > 0)
                if paid.sum() < common.MIN_N:
                    break
                sides.append(bc.salaries(resampler, frame, "geometric", member, f"w_{scenario}"))
            if len(sides) < 2:
                continue
            sizes = (sides[0].n, sides[1].n)
            # The median jumps between round salaries, so a second measure sits beside it.
            for measure in ("median", "trimmed_mean"):
                start, end = (side.statistic(measure) for side in sides)
                rows.append(
                    {"scenario": scenario, "experience_band": band, "measure": measure}
                    | change_fields(start, end, index[bc.LAST], sizes)
                )
    return rows


def shared_cells(frame: pd.DataFrame, by: list[str]) -> pd.Series:
    """Cell of each salaried posting; missing where the cell lacks 30 salaries in some year."""
    paid = frame[frame.has_comparable_salary]
    cell = paid[by[0]].str.cat([paid[c] for c in by[1:]], sep=" | ") if by else None
    cell = pd.Series("all", index=paid.index) if cell is None else cell
    sizes = pd.crosstab(cell, paid.year).reindex(columns=list(bc.YEARS), fill_value=0)
    kept = sizes.index[(sizes >= common.MIN_N).all(axis=1)]
    return cell[cell.isin(kept)].reindex(frame.index)


def standardised(
    resampler, frame: pd.DataFrame, cell: pd.Series, weight: str
) -> tuple[dict, float]:
    """Geometric mean salary per year with every year given the same mix of cells.

    The mix is that of the four years together. Returns (value, replicates) per year and the
    share of salaried postings that fall in the cells used.
    """
    used = cell.notna().to_numpy() & (frame[weight].to_numpy() > 0)
    codes, names = pd.factorize(cell[used], sort=True)
    part = frame[used]
    year = part.year.to_numpy() - bc.FIRST
    combined = year * len(names) + codes
    bins = len(bc.YEARS) * len(names)
    weights = part[weight].to_numpy()
    cluster = part["cluster"].to_numpy()
    size = resampler.histogram(cluster, combined, bins, weights)
    # Weighted sums of log salary; the histogram adds up whatever weight it is given.
    total = resampler.histogram(cluster, combined, bins, weights * np.log(part.geometric))
    shape = (len(bc.YEARS), len(names))
    mix = size.point.reshape(shape).sum(axis=0)
    mix = mix / mix.sum()
    point = bc.ratio(total.point, size.point).reshape(shape) @ mix
    draws = bc.ratio(total.draws, size.draws).reshape(-1, *shape) @ mix
    found = {y: (float(np.exp(point[i])), np.exp(draws[:, i])) for i, y in enumerate(bc.YEARS)}
    paid = frame.loc[frame.has_comparable_salary.to_numpy(), weight].sum()
    return found, float(weights.sum() / paid)


def composition_rows(resampler, frame: pd.DataFrame, index: dict[int, float]) -> list[dict]:
    rows = []
    for name, by in ADJUSTMENTS.items():
        cell = shared_cells(frame, by)
        found, coverage = standardised(resampler, frame, cell, "w_all")
        sizes = [int((cell.notna() & (frame.year == y)).sum()) for y in (bc.FIRST, bc.LAST)]
        rows.append(
            {"held_fixed": name, "cells": int(cell.nunique()), "coverage": coverage}
            | change_fields(found[bc.FIRST], found[bc.LAST], index[bc.LAST], tuple(sizes))
        )
    return rows


def group_row(resampler, frame, dimension, group, band, year, member, weight="w_all"):
    """Quartiles of one cell; None under 30 salaries."""
    member = np.asarray(member, dtype=bool)
    if (member & frame.has_comparable_salary.to_numpy() & (frame[weight] > 0)).sum() < common.MIN_N:
        return None
    cell = bc.salaries(resampler, frame, "geometric", member, weight)
    median, draws = cell.statistic("median")
    low, high = bc.interval(draws)
    return {
        "dimension": dimension,
        "group": group,
        "experience_band": band,
        "year": year,
        "n": cell.n,
        "p25": cell.statistic("p25")[0],
        "median": median,
        "p75": cell.statistic("p75")[0],
        "ci_low": low,
        "ci_high": high,
    }


def group_rows(resampler, frame: pd.DataFrame, weight: str = "w_all") -> list[dict]:
    """Salary cells within one year; pooling years would mix a change over time into them."""
    main_scenario = weight == "w_all"
    periods = [(str(y), (frame.year == y).to_numpy()) for y in bc.YEARS]
    rows = []
    for period, in_period in periods:
        for band in bc.BANDS:
            member = in_period & (frame.experience_band == band).to_numpy()
            rows.append(group_row(resampler, frame, "experience", band, "", period, member, weight))
        # Industries are only comparable inside a year; other ways of counting check the last.
        latest = period == str(bc.LAST)
        industries = sorted(frame.industry_group.unique()) if main_scenario or latest else []
        for industry in industries:
            member = in_period & (frame.industry_group == industry).to_numpy()
            rows.append(
                group_row(resampler, frame, "industry", industry, "", period, member, weight)
            )
            for band in bc.BANDS if main_scenario and latest else ():
                cell = member & (frame.experience_band == band).to_numpy()
                rows.append(
                    group_row(resampler, frame, "industry_experience", industry, band, period, cell)
                )
    scenario = weight.removeprefix("w_")
    return [{"scenario": scenario} | row for row in rows if row]


def mix_rows(frame: pd.DataFrame) -> list[dict]:
    totals = frame.groupby("year").size()
    counts = frame.groupby(["industry_group", "year"]).size()
    return [
        {
            "industry_group": industry,
            "year": year,
            "count": int(count),
            "n": int(totals[year]),
            "share": float(count / totals[year]),
        }
        for (industry, year), count in counts.items()
    ]


def median_position_rows(frame: pd.DataFrame) -> list[dict]:
    """How close the arithmetic median of 2025 sits to the next round salary."""
    rows = []
    for scenario in ("all", "with_reposts"):
        paid = frame[(frame.year == bc.LAST) & frame.has_comparable_salary]
        weight = paid[f"w_{scenario}"]
        for limit in (12.0, 12.25, 12.5):
            rows.append(
                {
                    "scenario": scenario,
                    "year": bc.LAST,
                    "salary": limit,
                    "share_below": float(weight[paid.arithmetic < limit].sum() / weight.sum()),
                    "share_at_or_below": float(
                        weight[paid.arithmetic <= limit].sum() / weight.sum()
                    ),
                    "n": int(weight.sum()),
                }
            )
    return rows


def industry_name_rows() -> list[dict]:
    """The first industry as the source writes it, to see whether the list itself changed."""
    with common.connect() as connection:
        frame = connection.execute(
            r"""
            select
                lower(nfc_normalize(trim(regexp_split_to_array(job_industry, ' / |,')[1])))
                    as industry_name,
                count(*) filter (where year = 2022) as n_2022,
                count(*) filter (where year = 2023) as n_2023,
                count(*) filter (where year = 2024) as n_2024,
                count(*) filter (where year = 2025) as n_2025
            from stg_postings
            where source_group = 'A' and year between 2022 and 2025
            group by 1
            having count(*) >= 30
            order by 1
            """
        ).df()
    return frame.to_dict("records")


def status_rows(resampler, frame: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    """Why a salary cannot be used, per year, and the change of each outcome."""
    yearly, changes = [], []
    for scenario in bc.SCENARIOS:
        for status in STATUSES:
            flag = frame.salary_status == status
            shares = {
                year: bc.share(resampler, frame, flag, frame.year == year, f"w_{scenario}")
                for year in bc.YEARS
            }
            yearly += [
                {"scenario": scenario, "status": status, "year": year} | found.fields()
                for year, found in shares.items()
            ]
            changes.append(
                {"scenario": scenario, "status": status}
                | bc.change_row(shares[bc.FIRST], shares[bc.LAST])
            )
    return yearly, changes


def main() -> None:
    out = config.RESULTS_DIR
    frame, _ = bc.load()
    resampler = bc.Resampler(int(frame["cluster"].max()) + 1)
    prices = price_index()
    index = {int(row["year"]): float(row["price_index"]) for row in prices}

    yearly, changes = year_rows(resampler, frame, index)
    common.write_csv(out / "b_b1_price_index.csv", prices)
    common.write_csv(out / "b_b1_salary_year.csv", yearly)
    common.write_csv(out / "b_b1_changes.csv", changes)
    common.write_csv(out / "b_b1_band_changes.csv", band_change_rows(resampler, frame, index))
    common.write_csv(out / "b_b1_composition.csv", composition_rows(resampler, frame, index))
    common.write_csv(
        out / "b_b2_salary_groups.csv",
        [row for name in bc.SCENARIOS for row in group_rows(resampler, frame, f"w_{name}")],
    )
    common.write_csv(out / "b_b1_median_position.csv", median_position_rows(frame))
    common.write_csv(out / "b_b2_industry_mix.csv", mix_rows(frame))
    common.write_csv(out / "b_b2_industry_names.csv", industry_name_rows())
    statuses, status_changes = status_rows(resampler, frame)
    common.write_csv(out / "b_b2_salary_status.csv", statuses)
    common.write_csv(out / "b_b2_salary_status_changes.csv", status_changes)
    print(f"wrote b_b1_* and b_b2_* to {out}")


if __name__ == "__main__":
    main()
