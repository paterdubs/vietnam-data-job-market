"""A3: which headline results change when one source group is left out.

``python -m analysis.a_leave_one_out``

The list of checked results and the rule for calling one changed are written to
``a_a3_plan.json`` before any of them is computed.
"""

from collections.abc import Callable

import numpy as np
import pandas as pd

from analysis import common
from vnjobs import config

REPLICATES = 1000
TREND_YEARS = (2022, 2025)
TREND_POOL = (2022, 2023, 2024, 2025)
TOP = 5
UP, DOWN, UNSURE, TOO_FEW = "tăng", "giảm", "chưa đủ bằng chứng", "không đủ tin"

# Which source groups each scenario keeps. Comparisons across years are sound only inside group
# A; "only_A" is that reference, the other scenarios show what pooling would have said.
TREND_SCENARIOS = {
    "all": ("A", "B", "C"),
    "drop_A": ("B", "C"),
    "drop_B": ("A", "C"),
    "drop_C": ("A", "B"),
    "only_A": ("A",),
}
CURRENT_SCENARIOS = {name: TREND_SCENARIOS[name] for name in ("all", "drop_A", "drop_B", "drop_C")}

BANDS = ("Không yêu cầu hoặc dưới 1 năm", "1 năm", "2 năm", "3-4 năm", "5 năm trở lên")

PLAN = {
    "trend": {
        "salary_nominal": "Median monthly salary, nominal, 2025 minus 2022",
        "salary_real": "Median monthly salary in 2022 prices, 2025 minus 2022",
        "entry_field": "Share of entry-level postings by the experience field, 2025 minus 2022",
        "entry_text": "Share of entry-level postings after reading the text, 2025 minus 2022",
        "disclosure": "Share of postings with a readable salary, 2025 minus 2022",
        "salary_by_experience": "Median salary does not fall from one experience band to the next, "
        "2022-2025",
        "top_provinces": "Five provinces with the most postings (weighted), 2022-2025",
    },
    "current": {
        "top_skills": "Five most mentioned skills of Data/AI postings, 2025-2026",
        "role_order": "Data/AI roles ordered by number of postings, 2025-2026",
        "role_salary_order": "Data/AI roles ordered by median salary (roles with 30+ salaries)",
        "entry_gap": "Entry-level share, Data/AI minus all postings, 2025-2026",
    },
    "rule": (
        "A difference has a direction only when its 95% interval (companies resampled) does not "
        "contain zero and both sides have 30+ postings. A ranking is compared with the one of "
        "all groups pooled: same order, same items in another order, or other items. Salary by "
        "experience is judged on whether the medians ever fall."
    ),
    "scenarios": {"trend": list(TREND_SCENARIOS), "current": list(CURRENT_SCENARIOS)},
}


def weighted_median(sorted_values: np.ndarray, sorted_weights: np.ndarray) -> float:
    """Median of the values repeated by their integer weights; values must be sorted."""
    cumulative = np.cumsum(sorted_weights)
    total = cumulative[-1] if len(cumulative) else 0
    if total == 0:
        return float("nan")
    middle = [(total - 1) // 2, total // 2]
    return float(sorted_values[np.searchsorted(cumulative, middle, side="right")].mean())


def direction(low: float, high: float, smallest_n: int) -> str:
    if smallest_n < common.MIN_N:
        return TOO_FEW
    if low > 0:
        return UP
    if high < 0:
        return DOWN
    return UNSURE


def compare_order(reference: list[str], other: list[str]) -> str:
    """How an ordering differs from the reference one, judged on the items both may hold."""
    if not other or not reference:
        return TOO_FEW
    if reference == other:
        return "giữ nguyên"
    if set(reference) == set(other):
        return "cùng nhóm, khác thứ tự"
    return "khác thành phần"


def rising(values: list[float]) -> str:
    """Whether medians never fall from one experience band to the next."""
    if len(values) < 2:
        return TOO_FEW
    falls = any(later < earlier for earlier, later in zip(values, values[1:], strict=False))
    return "không tăng đều" if falls else "không giảm khi kinh nghiệm tăng"


def ranked(totals: pd.Series, limit: int | None = None) -> list[str]:
    """Names by descending value; equal values by name, so that reruns agree."""
    frame = totals.rename("value").rename_axis("name").reset_index()
    frame = frame.sort_values(["value", "name"], ascending=[False, True])
    return frame["name"].tolist()[:limit]


def intervals(
    statistics: list[Callable[[np.ndarray], float]], clusters: int
) -> list[tuple[float, float]]:
    """Intervals of several statistics of the company weights, from the same resamples."""
    draws = np.array(
        [[f(w) for f in statistics] for w in common.bootstrap_weights(clusters, REPLICATES)]
    )
    return [common.percentile_interval(column[np.isfinite(column)]) for column in draws.T]


def share_statistic(
    cluster: np.ndarray, flag: np.ndarray, member: np.ndarray, clusters: int
) -> Callable[[np.ndarray], float]:
    """Share of flagged postings among the members, from per-company counts."""
    hits = np.bincount(cluster[member & flag], minlength=clusters)
    size = np.bincount(cluster[member], minlength=clusters)

    def share(weights):
        total = weights @ size
        return float(weights @ hits / total) if total else float("nan")

    return share


def median_statistic(
    cluster: np.ndarray, values: np.ndarray, member: np.ndarray
) -> Callable[[np.ndarray], float]:
    """Median of the members that have a value."""
    chosen = member & np.isfinite(values)
    levels, codes = np.unique(values[chosen], return_inverse=True)
    # Postings of one company with the same value are one entry, which keeps resampling fast.
    pairs, repeats = np.unique(cluster[chosen] * len(levels) + codes, return_counts=True)
    owners, codes = np.divmod(pairs, max(len(levels), 1))

    def median(weights):
        counts = np.bincount(codes, weights=weights[owners] * repeats, minlength=len(levels))
        return weighted_median(levels, counts)

    return median


def difference_rows(postings: pd.DataFrame, scenario: str) -> list[dict]:
    """The five year-over-year differences of one scenario."""
    frame = postings[
        postings.source_group.isin(TREND_SCENARIOS[scenario]) & postings.year.isin(TREND_YEARS)
    ]
    cluster, clusters = frame["cluster"].to_numpy(), int(postings["cluster"].max()) + 1
    members = [frame.year.to_numpy() == year for year in TREND_YEARS]
    measures = []  # name, statistic of each year, postings behind each year

    for name, column in (
        ("salary_nominal", "monthly_salary_million_vnd"),
        ("salary_real", "real_monthly_salary_million_vnd"),
    ):
        values = frame[column].to_numpy(dtype=float)
        sides = [median_statistic(cluster, values, member) for member in members]
        sizes = [int((member & np.isfinite(values)).sum()) for member in members]
        measures.append((name, sides, sizes))

    for name, column in (
        ("entry_field", "entry_from_experience"),
        ("entry_text", "is_entry_level"),
        ("disclosure", "has_readable_salary"),
    ):
        flag = frame[column].to_numpy(dtype=bool)
        sides = [share_statistic(cluster, flag, member, clusters) for member in members]
        measures.append((name, sides, [int(member.sum()) for member in members]))

    changes = [lambda w, a=a, b=b: b(w) - a(w) for _, (a, b), _ in measures]
    once = np.ones(clusters, dtype=np.int64)
    rows = []
    for (name, sides, sizes), (low, high) in zip(
        measures, intervals(changes, clusters), strict=True
    ):
        start, end = (side(once) for side in sides)
        rows.append(
            {
                "part": "trend",
                "result": name,
                "scenario": scenario,
                "value_2022": start,
                "value_2025": end,
                "difference": end - start,
                "ci_low": low,
                "ci_high": high,
                "n_2022": sizes[0],
                "n_2025": sizes[1],
                "verdict": direction(low, high, min(sizes)),
            }
        )
    return rows


def entry_gap_row(postings: pd.DataFrame, scenario: str) -> dict:
    frame = postings[
        postings.source_group.isin(CURRENT_SCENARIOS[scenario]) & postings.in_current_scope
    ]
    cluster, clusters = frame["cluster"].to_numpy(), int(postings["cluster"].max()) + 1
    flag = frame["is_entry_level"].to_numpy(dtype=bool)
    data_ai = frame["is_data_ai"].to_numpy(dtype=bool)
    ours = share_statistic(cluster, flag, data_ai, clusters)
    everyone = share_statistic(cluster, flag, np.ones(len(frame), dtype=bool), clusters)

    def gap(weights):
        return ours(weights) - everyone(weights)

    [(low, high)] = intervals([gap], clusters)
    once = np.ones(clusters, dtype=np.int64)
    return {
        "scenario": scenario,
        "data_ai_share": ours(once),
        "all_share": everyone(once),
        "difference": gap(once),
        "ci_low": low,
        "ci_high": high,
        "n_data_ai": int(data_ai.sum()),
        "n_all": len(frame),
        "verdict": direction(low, high, int(data_ai.sum())),
    }


def share_item(name: str, hits: float, size: int) -> tuple:
    """A ranked share with its Wilson interval."""
    return name, hits / size, size, common.wilson(hits, size)


def median_items(frame: pd.DataFrame, column: str, names: list[str]) -> list[tuple]:
    """Median salary of each named cell, with an interval from resampling companies."""
    cluster, clusters = frame["cluster"].to_numpy(), int(frame["cluster"].max()) + 1
    values = frame["monthly_salary_million_vnd"].to_numpy(dtype=float)
    members = [frame[column].to_numpy() == name for name in names]
    medians = [median_statistic(cluster, values, member) for member in members]
    once = np.ones(clusters, dtype=np.int64)
    return [
        (name, median(once), int(member.sum()), interval)
        for name, median, member, interval in zip(
            names, medians, members, intervals(medians, clusters), strict=True
        )
    ]


def salary_by_experience(postings: pd.DataFrame, groups: tuple) -> list[tuple]:
    frame = postings[
        postings.source_group.isin(groups)
        & postings.year.isin(TREND_POOL)
        & postings.has_comparable_salary
    ]
    sizes = frame.groupby("experience_band").size()
    bands = [band for band in BANDS if sizes.get(band, 0) >= common.MIN_N]
    return median_items(frame, "experience_band", bands)


def top_provinces(postings: pd.DataFrame, places: pd.DataFrame, groups: tuple) -> list[tuple]:
    ids = postings.loc[postings.source_group.isin(groups) & postings.year.isin(TREND_POOL), "id"]
    frame = places[places.id.isin(ids) & (places.province != "unknown")]
    weights = frame.groupby("province")["weight"].sum()
    return [
        share_item(name, float(weights[name]), len(ids)) for name in ranked(weights.round(6), TOP)
    ]


def top_skills(postings: pd.DataFrame, skills: pd.DataFrame, groups: tuple) -> list[tuple]:
    ids = postings.loc[
        postings.source_group.isin(groups)
        & postings.in_current_scope
        & postings.is_data_ai
        & postings.has_requirements,
        "id",
    ]
    if len(ids) < common.MIN_N:
        return []
    counts = skills[skills.id.isin(ids)].groupby("skill").size()
    return [share_item(name, int(counts[name]), len(ids)) for name in ranked(counts, TOP)]


def role_order(postings: pd.DataFrame, groups: tuple) -> list[tuple]:
    frame = postings[
        postings.source_group.isin(groups) & postings.in_current_scope & postings.is_data_ai
    ]
    counts = frame.groupby("role").size()
    return [
        share_item(name, int(counts[name]), len(frame))
        for name in ranked(counts)
        if counts[name] >= common.MIN_N
    ]


def role_salary_order(postings: pd.DataFrame, groups: tuple) -> list[tuple]:
    frame = postings[
        postings.source_group.isin(groups)
        & postings.in_current_scope
        & postings.is_data_ai
        & postings.has_comparable_salary
    ]
    cells = frame.groupby("role")["monthly_salary_million_vnd"].agg(["median", "size"])
    cells = cells[cells["size"] >= common.MIN_N]
    return median_items(frame, "role", ranked(cells["median"]))


def ordering_rows(part: str, result: str, orders: dict[str, list[tuple]]) -> list[dict]:
    """One row per ranked item, with the verdict of its scenario against all groups pooled."""
    rows = []
    reference = [name for name, *_ in orders["all"]]
    for scenario, items in orders.items():
        names = [name for name, *_ in items]
        # An item without 30 postings in this scenario cannot be ranked, so it is left out of
        # both sides of the comparison.
        if result == "salary_by_experience":
            verdict = rising([item[1] for item in items])
            if len(items) < len(BANDS):
                verdict += f" ({len(items)}/{len(BANDS)} mức đủ tin)"
        elif result in ("role_order", "role_salary_order"):
            kept = [name for name in reference if name in names]
            common_names = [name for name in names if name in reference]
            verdict = compare_order(kept, common_names) if len(kept) > 1 else TOO_FEW
            if verdict == "giữ nguyên" and len(kept) < len(reference):
                verdict = f"giữ nguyên ở {len(kept)}/{len(reference)} vị trí đủ tin"
        else:
            verdict = compare_order(reference, names)
        if not items:
            rows.append(
                _ordering_row(part, result, scenario, None, (None, None, None, None), verdict)
            )
        rows += [
            _ordering_row(part, result, scenario, rank, item, verdict)
            for rank, item in enumerate(items, start=1)
        ]
    return rows


def _ordering_row(part, result, scenario, rank, item, verdict) -> dict:
    name, value, n, interval = item
    low, high = interval or (None, None)
    return {
        "part": part,
        "result": result,
        "scenario": scenario,
        "rank": rank,
        "item": name,
        "value": value,
        "ci_low": low,
        "ci_high": high,
        "n": n,
        "verdict": verdict,
    }


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    with common.connect() as connection:
        postings = connection.execute(
            """
            select
                id, year, source_group, role, is_data_ai, company_key, has_requirements,
                experience_band, entry_from_experience, is_entry_level, has_comparable_salary,
                monthly_salary_million_vnd, real_monthly_salary_million_vnd,
                salary_status = 'ok' as has_readable_salary, in_current_scope
            from fact_postings
            order by id
            """
        ).df()
        places = connection.execute(
            "select id, province, weight from bridge_posting_province order by id, province"
        ).df()
        skills = connection.execute(
            "select id, skill from bridge_posting_skill order by id, skill"
        ).df()
    cluster = common.cluster_codes(postings["company_key"], postings["id"])
    return postings.assign(cluster=cluster), places, skills


def main() -> None:
    out = config.RESULTS_DIR
    common.write_json(out / "a_a3_plan.json", PLAN)
    postings, places, skills = load()

    differences = [row for s in TREND_SCENARIOS for row in difference_rows(postings, s)]
    common.write_csv(out / "a_a3_trend.csv", differences)
    common.write_csv(
        out / "a_a3_entry_gap.csv", [entry_gap_row(postings, s) for s in CURRENT_SCENARIOS]
    )

    orderings = []
    for part, result, scenarios, build in (
        ("trend", "salary_by_experience", TREND_SCENARIOS, salary_by_experience),
        ("trend", "top_provinces", TREND_SCENARIOS,
         lambda p, g: top_provinces(p, places, g)),
        ("current", "top_skills", CURRENT_SCENARIOS, lambda p, g: top_skills(p, skills, g)),
        ("current", "role_order", CURRENT_SCENARIOS, role_order),
        ("current", "role_salary_order", CURRENT_SCENARIOS, role_salary_order),
    ):  # fmt: skip
        orders = {name: build(postings, groups) for name, groups in scenarios.items()}
        orderings += ordering_rows(part, result, orders)
    common.write_csv(out / "a_a3_orderings.csv", orderings)
    print(f"wrote a_a3_* to {out}")


if __name__ == "__main__":
    main()
