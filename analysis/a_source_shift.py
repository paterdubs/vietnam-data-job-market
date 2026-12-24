"""A1 and A2: the source mix by year, and how much of the Data/AI rise comes with it.

``python -m analysis.a_source_shift``

The pooled rate of a year is the sum over source groups of ``share x rate``. Its change between
two years is split with the symmetric (Kitagawa) formula:

    composition = sum(change in share x average rate of the two years)
    within      = sum(change in rate  x average share of the two years), one term per group

The two add up to the change exactly. Intervals come from a bootstrap that resamples companies,
because postings of one company are not independent.
"""

import numpy as np
import pandas as pd

from analysis import common
from vnjobs import config

YEARS = (2022, 2023, 2024, 2025, 2026)
GROUPS = ("A", "B", "C")
BASE_YEAR = 2022
END_YEARS = (2025, 2026)
REPLICATES = 2000
PER = 10_000

# Ways of cutting the postings into sources. "ab_merged" asks what happens if A and B are one
# source that writes salaries in two ways.
GROUPINGS = {"abc": (("A",), ("B",), ("C",)), "ab_merged": (("A", "B"), ("C",))}
SCOPES = {"all": GROUPS, "A": ("A",), "B": ("B",), "C": ("C",), "AB": ("A", "B")}
# The symmetric formula is the main one. The other two hold one year fixed and leave a separate
# interaction term; they show how much the split depends on the choice.
METHODS = ("symmetric", "start_year", "end_year")


def decompose(k0, n0, k1, n1, method: str = "symmetric") -> dict[str, np.ndarray]:
    """Split the change of a pooled rate; the last axis of the counts is the source group.

    ``within`` keeps one value per group. A group without postings in one year gets the rate of
    the other year, so that its whole effect counts as composition.
    """
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}")
    k0, n0, k1, n1 = (np.asarray(a, dtype=float) for a in (k0, n0, k1, n1))
    s0 = n0 / n0.sum(axis=-1, keepdims=True)
    s1 = n1 / n1.sum(axis=-1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        r0, r1 = k0 / n0, k1 / n1
    r0, r1 = np.where(n0 > 0, r0, r1), np.where(n1 > 0, r1, r0)
    r0, r1 = np.nan_to_num(r0), np.nan_to_num(r1)
    ds, dr = s1 - s0, r1 - r0
    rate_weight, share_weight = {
        "symmetric": ((r0 + r1) / 2, (s0 + s1) / 2),
        "start_year": (r0, s0),
        "end_year": (r1, s1),
    }[method]
    composition = (ds * rate_weight).sum(axis=-1)
    within = dr * share_weight
    total = (s1 * r1).sum(axis=-1) - (s0 * r0).sum(axis=-1)
    return {
        "total": total,
        "composition": composition,
        "within": within,
        "interaction": total - composition - within.sum(axis=-1),
    }


def company_counts(postings: pd.DataFrame) -> np.ndarray:
    """Array cluster x year x group x (postings, Data/AI postings)."""
    cluster = common.cluster_codes(postings["company_key"], postings["id"])
    year = pd.Categorical(postings["year"], categories=YEARS).codes
    group = pd.Categorical(postings["source_group"], categories=GROUPS).codes
    if (year < 0).any() or (group < 0).any():
        raise ValueError("a posting has an unexpected year or source group")
    counts = np.zeros((cluster.max() + 1, len(YEARS), len(GROUPS), 2), dtype=np.int64)
    np.add.at(counts, (cluster, year, group, 0), 1)
    np.add.at(counts, (cluster, year, group, 1), postings["is_data_ai"].to_numpy(dtype=np.int64))
    return counts


def replicate_totals(counts: np.ndarray, replicates: int = REPLICATES) -> np.ndarray:
    """Year x group x measure totals of every bootstrap replicate."""
    flat = counts.reshape(len(counts), -1)
    totals = [w @ flat for w in common.bootstrap_weights(len(counts), replicates)]
    return np.array(totals).reshape(replicates, *counts.shape[1:])


def merged(totals: np.ndarray, parts: tuple[tuple[str, ...], ...]) -> np.ndarray:
    """Add up the source groups of each part; the group axis is second to last."""
    sums = [totals[..., [GROUPS.index(g) for g in part], :].sum(axis=-2) for part in parts]
    return np.stack(sums, axis=-2)


def rate_rows(point: np.ndarray, replicates: np.ndarray, companies: dict) -> list[dict]:
    rows = []
    for y, year in enumerate(YEARS):
        for scope, groups in SCOPES.items():
            n, k = merged(point[y], (groups,))[0]
            draws = merged(replicates[:, y], (groups,))[:, 0]
            with np.errstate(invalid="ignore", divide="ignore"):
                rates = draws[:, 1] / draws[:, 0] * PER
            low, high = common.percentile_interval(rates[draws[:, 0] > 0])
            wilson_low, wilson_high = common.wilson(int(k), int(n))
            rows.append(
                {
                    "year": year,
                    "source_group": scope,
                    "n": int(n),
                    "data_ai": int(k),
                    "data_ai_companies": companies[year, scope],
                    "per_10k": k / n * PER,
                    "ci_low": low,
                    "ci_high": high,
                    "wilson_low": wilson_low * PER,
                    "wilson_high": wilson_high * PER,
                    "reportable": bool(n >= common.MIN_N),
                    "few_data_ai": bool(k < common.MIN_N),
                }
            )
    return rows


def change_rows(point: np.ndarray, replicates: np.ndarray) -> list[dict]:
    """Change of the rate within one scope, without any decomposition."""
    rows = []
    for scope, groups in SCOPES.items():
        for end in END_YEARS:
            years = [YEARS.index(BASE_YEAR), YEARS.index(end)]
            (n0, k0), (n1, k1) = merged(point[years], (groups,))[:, 0]
            draws = merged(replicates[:, years], (groups,))[:, :, 0]
            with np.errstate(invalid="ignore", divide="ignore"):
                rates = draws[..., 1] / draws[..., 0] * PER
            change = rates[:, 1] - rates[:, 0]
            low, high = common.percentile_interval(change[np.isfinite(change)])
            rows.append(
                {
                    "source_group": scope,
                    "start_year": BASE_YEAR,
                    "end_year": end,
                    "start_per_10k": k0 / n0 * PER,
                    "end_per_10k": k1 / n1 * PER,
                    "change_per_10k": (k1 / n1 - k0 / n0) * PER,
                    "ci_low": low,
                    "ci_high": high,
                    "ratio": (k1 / n1) / (k0 / n0) if k0 else None,
                    "start_n": int(n0),
                    "end_n": int(n1),
                    "start_data_ai": int(k0),
                    "end_data_ai": int(k1),
                }
            )
    return rows


def decomposition_rows(point: np.ndarray, replicates: np.ndarray) -> list[dict]:
    rows = []
    for grouping, parts in GROUPINGS.items():
        for end in END_YEARS:
            y0, y1 = YEARS.index(BASE_YEAR), YEARS.index(end)
            p0, p1 = merged(point[y0], parts), merged(point[y1], parts)
            b0, b1 = merged(replicates[:, y0], parts), merged(replicates[:, y1], parts)
            for method in METHODS:
                value = decompose(p0[:, 1], p0[:, 0], p1[:, 1], p1[:, 0], method)
                draws = decompose(b0[..., 1], b0[..., 0], b1[..., 1], b1[..., 0], method)
                cells = [
                    ("total", "all", value["total"], draws["total"]),
                    ("composition", "all", value["composition"], draws["composition"]),
                    ("within", "all", value["within"].sum(), draws["within"].sum(axis=-1)),
                ]
                cells += [
                    ("within", "".join(part), value["within"][i], draws["within"][:, i])
                    for i, part in enumerate(parts)
                ]
                if method != "symmetric":
                    cells.append(("interaction", "all", value["interaction"], draws["interaction"]))
                for component, group, estimate, draw in cells:
                    low, high = common.percentile_interval(draw * PER)
                    rows.append(
                        {
                            "grouping": grouping,
                            "start_year": BASE_YEAR,
                            "end_year": end,
                            "method": method,
                            "component": component,
                            "source_group": group,
                            "per_10k": float(estimate) * PER,
                            "ci_low": low,
                            "ci_high": high,
                            "share_of_total": float(estimate / value["total"]),
                        }
                    )
    return rows


def composition_rows(raw: pd.DataFrame, deduplicated: np.ndarray) -> list[dict]:
    rows = []
    for basis in ("raw", "deduplicated"):
        for y, year in enumerate(YEARS):
            if basis == "raw":
                counts = [
                    int(raw.loc[(raw.year == year) & (raw.source_group == g), "n"].sum())
                    for g in GROUPS
                ]
            else:
                counts = [int(n) for n in deduplicated[y, :, 0]]
            total = sum(counts)
            intervals = [common.wilson(n, total) for n in counts]
            rows += [
                {
                    "basis": basis,
                    "year": year,
                    "source_group": group,
                    "n": n,
                    "n_year": total,
                    "share": n / total,
                    "ci_low": low,
                    "ci_high": high,
                }
                for group, n, (low, high) in zip(GROUPS, counts, intervals, strict=True)
            ]
    return rows


# Evidence on whether A and B are separate sources. A posting is "the same" when company, title
# and description all match, as in the removal of reposts.
OVERLAP_SQL = """
with raw as (
    select year, source_group, company_hash, title_hash, content_md5
    from stg_posting_keys
    where year = 2022 and company_hash <> md5('')
),
companies as (
    select
        company_hash,
        bool_or(source_group = 'A') as in_a,
        bool_or(source_group = 'B') as in_b
    from raw
    group by company_hash
),
shared_postings as (
    select company_hash
    from raw
    where source_group in ('A', 'B')
    group by company_hash, title_hash, content_md5
    having count(distinct source_group) = 2
),
titles as (
    select distinct source_group, company_hash, title_hash from raw
)
select
    (select count(*) from companies where in_b) as b_companies,
    (select count(*) from companies where in_a and in_b) as b_companies_also_in_a,
    (select count(*) from shared_postings) as postings_in_both,
    (select count(*) from titles where source_group = 'B') as b_company_titles,
    (
        select count(*)
        from titles as b
        inner join titles as a using (company_hash, title_hash)
        where b.source_group = 'B' and a.source_group = 'A'
    ) as b_company_titles_also_in_a
"""

# Second clue: the wording of the job level differs by source.
POSITION_SQL = """
select source_group, count(distinct lower(trim(job_position))) as job_level_wordings
from stg_postings
group by source_group
order by source_group
"""


def main() -> None:
    with common.connect() as connection:
        postings = connection.execute(
            "select id, year, source_group, is_data_ai, company_key from fact_postings order by id"
        ).df()
        raw = connection.execute(
            "select year, source_group, count(*) as n from stg_posting_keys group by all"
        ).df()
        overlap = connection.execute(OVERLAP_SQL).df().iloc[0]
        wordings = connection.execute(POSITION_SQL).fetchall()

    counts = company_counts(postings)
    point = counts.sum(axis=0)
    replicates = replicate_totals(counts)
    cluster = common.cluster_codes(postings["company_key"], postings["id"])
    data_ai = postings.assign(cluster=cluster)[postings["is_data_ai"]]
    companies = {
        (year, scope): int(
            data_ai.loc[
                (data_ai.year == year) & data_ai.source_group.isin(groups), "cluster"
            ].nunique()
        )
        for year in YEARS
        for scope, groups in SCOPES.items()
    }

    out = config.RESULTS_DIR
    common.write_csv(out / "a_a1_composition.csv", composition_rows(raw, point))
    common.write_csv(out / "a_a2_rates.csv", rate_rows(point, replicates, companies))
    common.write_csv(out / "a_a2_changes.csv", change_rows(point, replicates))
    common.write_csv(out / "a_a2_decomposition.csv", decomposition_rows(point, replicates))
    common.write_json(
        out / "a_a2_setup.json",
        {
            "seed": common.SEED,
            "bootstrap_replicates": REPLICATES,
            "resampling_unit": "company; a posting without a company is its own unit",
            "clusters": len(counts),
            "rate_unit": PER,
            "overlap_of_a_and_b_2022": {key: int(value) for key, value in overlap.items()},
            "job_level_wordings": {group: int(n) for group, n in wordings},
        },
    )
    print(f"wrote a_a1_* and a_a2_* to {out}")


if __name__ == "__main__":
    main()
