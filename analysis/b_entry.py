"""B3: how many postings are open to newcomers, where they are and what they pay.

``python -m analysis.b_entry``
"""

import numpy as np
import pandas as pd

from analysis import a_leave_one_out as leave
from analysis import b_common as bc
from analysis import common
from vnjobs import config


def measures(frame: pd.DataFrame) -> dict[str, pd.Series]:
    """From the narrowest reading of "open to newcomers" to the full one."""
    field = frame.entry_from_experience.astype(bool)
    short = field | frame.entry_from_title.astype(bool) | frame.entry_from_job_type.astype(bool)
    return {
        "experience_field": field,
        "field_title_job_type": short,
        "full": frame.is_entry_level.astype(bool),
    }


def periods(frame: pd.DataFrame) -> list[tuple[str, np.ndarray]]:
    rows = [(str(y), (frame.year == y).to_numpy()) for y in bc.YEARS]
    return rows + [(bc.POOLED, np.ones(len(frame), dtype=bool))]


def entry_rows(resampler, frame: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    yearly, changes = [], []
    for scenario in bc.SCENARIOS:
        for name, flag in measures(frame).items():
            found = {
                period: bc.share(resampler, frame, flag, member, f"w_{scenario}")
                for period, member in periods(frame)
            }
            yearly += [
                {"scenario": scenario, "measure": name, "period": period} | value.fields()
                for period, value in found.items()
            ]
            changes.append(
                {"scenario": scenario, "measure": name}
                | bc.change_row(found[str(bc.FIRST)], found[str(bc.LAST)])
            )
    return yearly, changes


def field_value_rows() -> list[dict]:
    """What each source writes in the experience field (values used 30+ times)."""
    with common.connect() as connection:
        frame = connection.execute(
            """
            select
                source_group,
                trim(coalesce(experience_level, '')) as experience_value,
                count(*) as n
            from stg_postings
            where year between 2022 and 2025
            group by 1, 2
            having count(*) >= 30 or lower(trim(coalesce(experience_level, ''))) = 'không'
            order by 1, 3 desc, 2
            """
        ).df()
    return frame.to_dict("records")


def source_rows() -> list[dict]:
    """Newcomer shares per source group. A description of the sources, not a comparison of years."""
    with common.connect() as connection:
        frame = connection.execute(
            """
            select
                coalesce(source_group, 'all') as source_group,
                count(*) as n,
                avg(entry_from_experience::int) as experience_field_share,
                avg(is_entry_level::int) as full_share,
                count(*) filter (where experience_band = '1 năm') as n_one_year,
                count(*) filter (where experience_band = '1 năm' and entry_from_text)
                    as one_year_open,
                avg(entry_from_text::int) filter (where experience_band = '1 năm')
                    as one_year_open_share
            from fact_postings
            where year between 2022 and 2025
            group by rollup (source_group)
            order by 1
            """
        ).df()
        every_year = connection.execute(
            """
            select
                'all, every year' as source_group,
                count(*) as n,
                avg(entry_from_experience::int) as experience_field_share,
                avg(is_entry_level::int) as full_share,
                count(*) filter (where experience_band = '1 năm') as n_one_year,
                count(*) filter (where experience_band = '1 năm' and entry_from_text)
                    as one_year_open,
                avg(entry_from_text::int) filter (where experience_band = '1 năm')
                    as one_year_open_share
            from fact_postings
            """
        ).df()
    return frame.to_dict("records") + every_year.to_dict("records")


def industry_rows(resampler, frame: pd.DataFrame) -> list[dict]:
    """Newcomer share inside each industry, and the industry's part of all newcomer postings."""
    entry = frame.is_entry_level.astype(bool)
    rows = []
    for scenario in bc.SCENARIOS:
        weight = f"w_{scenario}"
        for period, in_period in periods(frame):
            # Other ways of counting are only needed to check the last year.
            if scenario != "all" and period != str(bc.LAST):
                continue
            entry_total = frame.loc[in_period & entry.to_numpy(), weight].sum()
            for industry in sorted(frame.industry_group.unique()):
                member = in_period & (frame.industry_group == industry).to_numpy()
                if frame.loc[member, weight].sum() < common.MIN_N:
                    continue
                found = bc.share(resampler, frame, entry, member, weight)
                rows.append(
                    {"scenario": scenario, "industry_group": industry, "period": period}
                    | found.fields()
                    | {
                        "share_of_entry_postings": found.count / entry_total,
                        "n_entry_postings": int(entry_total),
                    }
                )
    return rows


def salary_gap(resampler, frame: pd.DataFrame, member: np.ndarray, weight: str) -> dict | None:
    """Median salary of newcomer postings against the others; None under 30 on a side."""
    entry = frame.is_entry_level.to_numpy(dtype=bool)
    paid = frame.has_comparable_salary.to_numpy(dtype=bool) & (frame[weight].to_numpy() > 0)
    sides = [member & entry, member & ~entry]
    if min((side & paid).sum() for side in sides) < common.MIN_N:
        return None
    ours, others = (bc.salaries(resampler, frame, "geometric", side, weight) for side in sides)
    (our_value, our_draws), (their_value, their_draws) = (
        ours.statistic("median"),
        others.statistic("median"),
    )
    (our_mean, our_mean_draws), (their_mean, their_mean_draws) = (
        ours.statistic("trimmed_mean"),
        others.statistic("trimmed_mean"),
    )
    low, high = bc.interval(our_draws - their_draws)
    mean_low, mean_high = bc.interval(our_mean_draws - their_mean_draws)
    return {
        "n_entry": ours.n,
        "median_entry": our_value,
        "n_other": others.n,
        "median_other": their_value,
        "difference": our_value - their_value,
        "ci_low": low,
        "ci_high": high,
        "verdict": leave.direction(low, high, min(ours.n, others.n)),
        "trimmed_mean_difference": our_mean - their_mean,
        "trimmed_low": mean_low,
        "trimmed_high": mean_high,
    }


def salary_rows(resampler, frame: pd.DataFrame) -> list[dict]:
    """Within one year, so that no difference comes from comparing years."""
    rows = []
    for scenario in bc.SCENARIOS:
        for year in bc.YEARS:
            in_year = (frame.year == year).to_numpy()
            industries = [("Tất cả", in_year)]
            if scenario == "all" or year == bc.LAST:
                industries += [
                    (name, in_year & (frame.industry_group == name).to_numpy())
                    for name in sorted(frame.industry_group.unique())
                ]
            for industry, member in industries:
                found = salary_gap(resampler, frame, member, f"w_{scenario}")
                if found:
                    rows.append(
                        {"scenario": scenario, "year": year, "industry_group": industry} | found
                    )
    return rows


def main() -> None:
    out = config.RESULTS_DIR
    frame, _ = bc.load()
    resampler = bc.Resampler(int(frame["cluster"].max()) + 1)

    yearly, changes = entry_rows(resampler, frame)
    common.write_csv(out / "b_b3_entry_year.csv", yearly)
    common.write_csv(out / "b_b3_entry_changes.csv", changes)
    common.write_csv(out / "b_b3_field_values.csv", field_value_rows())
    common.write_csv(out / "b_b3_entry_by_source.csv", source_rows())
    common.write_csv(out / "b_b3_entry_industry.csv", industry_rows(resampler, frame))
    common.write_csv(out / "b_b3_entry_salary.csv", salary_rows(resampler, frame))
    print(f"wrote b_b3_* to {out}")


if __name__ == "__main__":
    main()
