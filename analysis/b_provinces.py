"""B4: where the postings are, and what they pay, over the 34 provinces.

``python -m analysis.b_provinces``

A posting naming n provinces counts 1/n in each (J11). Postings with no readable province are
"unknown" (J12); shares are given both with them in the denominator and without them.
"""

import numpy as np
import pandas as pd

from analysis import b_common as bc
from analysis import common
from vnjobs import config

UNKNOWN = "unknown"
HCM, HANOI = "TP. Hồ Chí Minh", "Hà Nội"
TWO_CITIES = "TP. Hồ Chí Minh + Hà Nội"
SCENARIOS = ("all", "one_per_company_title", "drop_top_1pct")
DENOMINATORS = ("all_postings", "known_place")


def joined(frame: pd.DataFrame, places: pd.DataFrame) -> pd.DataFrame:
    """One row per posting and province, with what is needed about the posting."""
    columns = ["id", "year", "cluster", "has_comparable_salary", "geometric"]
    columns += [f"w_{name}" for name in SCENARIOS]
    return places.merge(frame[columns], on="id", how="inner", validate="many_to_one")


def shares_of(resampler, rows: pd.DataFrame, weight: str, denominator: str) -> dict:
    """Weighted share of every province, and of the two largest cities together."""
    if denominator == "known_place":
        rows = rows[rows.province != UNKNOWN]
    codes, names = pd.factorize(rows.province, sort=True)
    counts = resampler.histogram(
        rows.cluster.to_numpy(),
        codes,
        len(names),
        rows.weight.to_numpy() * rows[weight].to_numpy(),
    )
    size, size_draws = counts.point.sum(), counts.draws.sum(axis=1)
    groups = [(name, [i]) for i, name in enumerate(names)]
    cities = [i for i, name in enumerate(names) if name in (HCM, HANOI)]
    groups.append((TWO_CITIES, cities))
    return {
        name: bc.Share(
            float(counts.point[index].sum()),
            float(size),
            float(counts.point[index].sum() / size),
            bc.ratio(counts.draws[:, index].sum(axis=1), size_draws),
        )
        for name, index in groups
    }


def keep(scenario: str, denominator: str, period) -> bool:
    """Every row of the main count; the others only repeat the last year and the pooled years."""
    if scenario == "all":
        return True
    return denominator == "all_postings" and period in (bc.LAST, bc.POOLED)


def share_rows(resampler, rows: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    yearly, changes = [], []
    for scenario in SCENARIOS:
        for denominator in DENOMINATORS:
            found = {}
            for period in [*bc.YEARS, bc.POOLED]:
                part = rows if period == bc.POOLED else rows[rows.year == period]
                found[period] = shares_of(resampler, part, f"w_{scenario}", denominator)
                yearly += [
                    {
                        "scenario": scenario,
                        "denominator": denominator,
                        "period": str(period),
                        "province": name,
                    }
                    | value.fields()
                    for name, value in found[period].items()
                    if keep(scenario, denominator, period)
                ]
            for name in (HCM, HANOI, TWO_CITIES, UNKNOWN):
                if name in found[bc.FIRST]:
                    changes.append(
                        {"scenario": scenario, "denominator": denominator, "province": name}
                        | bc.change_row(found[bc.FIRST][name], found[bc.LAST][name])
                    )
    return yearly, changes


def salary_rows(resampler, rows: pd.DataFrame) -> list[dict]:
    """Median salary of the postings naming each province (each counted once per province)."""
    out = []
    for scenario in SCENARIOS:
        weight = f"w_{scenario}"
        for period in [bc.LAST]:
            part = rows[rows.year == period]
            for province in sorted(part.province.unique()):
                member = (part.province == province).to_numpy()
                paid = member & part.has_comparable_salary.to_numpy() & (part[weight] > 0)
                if paid.sum() < common.MIN_N:
                    continue
                cell = bc.salaries(resampler, part, "geometric", member, weight)
                median, draws = cell.statistic("median")
                low, high = bc.interval(np.asarray(draws))
                out.append(
                    {
                        "scenario": scenario,
                        "period": str(period),
                        "province": province,
                        "n": cell.n,
                        "p25": cell.statistic("p25")[0],
                        "median": median,
                        "p75": cell.statistic("p75")[0],
                        "ci_low": low,
                        "ci_high": high,
                    }
                )
    return out


def main() -> None:
    out = config.RESULTS_DIR
    frame, places = bc.load()
    resampler = bc.Resampler(int(frame["cluster"].max()) + 1)
    rows = joined(frame, places)

    yearly, changes = share_rows(resampler, rows)
    common.write_csv(out / "b_b4_province_shares.csv", yearly)
    common.write_csv(out / "b_b4_province_changes.csv", changes)
    common.write_csv(out / "b_b4_province_salary.csv", salary_rows(resampler, rows))
    print(f"wrote b_b4_* to {out}")


if __name__ == "__main__":
    main()
