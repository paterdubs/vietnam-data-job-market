"""C4: monthly salary by role and experience, and which postings state a salary at all.

``python -m analysis.c_salary``

Only cells with 30+ comparable salaries are reported. The intervals of medians come from
resampling companies.
"""

import numpy as np
import pandas as pd

from analysis import a_leave_one_out as leave
from analysis import c_common as cc
from analysis import common
from vnjobs import config

VALUE = "monthly_salary_million_vnd"
BANDS = leave.BANDS
CONTRASTS = (
    ("role", "AI/ML Engineer", "Data Analyst"),
    ("role", "Data Engineer", "Data Analyst"),
    ("role", "AI/ML Engineer", "Data Engineer"),
    ("source_group", "C", "A"),
)


def cells(frame: pd.DataFrame) -> list[tuple[str, str, str, str, np.ndarray]]:
    """(breakdown, role, experience band, source group, membership) of every candidate cell."""
    everyone = np.ones(len(frame), dtype=bool)
    role = frame["role"].to_numpy()
    band = frame["experience_band"].to_numpy()
    source = frame["source_group"].to_numpy()
    entry = frame["is_entry_level"].to_numpy(dtype=bool)
    roles = sorted(set(role))
    out = [("all", "", "", "", everyone), ("entry_level", "", "", "", entry)]
    out += [("role", r, "", "", role == r) for r in roles]
    out += [("experience", "", b, "", band == b) for b in BANDS]
    out += [("source_group", "", "", s, source == s) for s in sorted(set(source))]
    out += [("role_experience", r, b, "", (role == r) & (band == b)) for r in roles for b in BANDS]
    out += [("role_entry_level", r, "", "", (role == r) & entry) for r in roles]
    return out


def cell_rows(postings: pd.DataFrame) -> list[dict]:
    clusters = int(postings["cluster"].max()) + 1
    rows = []
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings) & postings.has_comparable_salary]
        cluster = frame["cluster"].to_numpy()
        values = frame[VALUE].to_numpy(dtype=float)
        large = [c for c in cells(frame) if c[4].sum() >= common.MIN_N]
        if not large:
            continue
        medians = [leave.median_statistic(cluster, values, c[4]) for c in large]
        once = np.ones(clusters, dtype=np.int64)
        for (breakdown, role, band, source, member), median, (low, high) in zip(
            large, medians, leave.intervals(medians, clusters), strict=True
        ):
            p25, p75 = np.quantile(values[member], [0.25, 0.75])
            rows.append(
                {
                    "scenario": scenario,
                    "breakdown": breakdown,
                    "role": role,
                    "experience_band": band,
                    "source_group": source,
                    "n": int(member.sum()),
                    "n_companies": len(np.unique(cluster[member])),
                    "p25": float(p25),
                    "median": median(once),
                    "p75": float(p75),
                    "ci_low": low,
                    "ci_high": high,
                }
            )
    return rows


def contrast_rows(postings: pd.DataFrame) -> list[dict]:
    """Difference of two medians, both sides from the same resamples."""
    clusters = int(postings["cluster"].max()) + 1
    once = np.ones(clusters, dtype=np.int64)
    rows = []
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings) & postings.has_comparable_salary]
        cluster = frame["cluster"].to_numpy()
        values = frame[VALUE].to_numpy(dtype=float)
        for column, a, b in CONTRASTS:
            members = [frame[column].to_numpy() == name for name in (a, b)]
            sizes = [int(m.sum()) for m in members]
            if min(sizes) < common.MIN_N:
                continue
            first, second = (leave.median_statistic(cluster, values, m) for m in members)
            [(low, high)] = leave.intervals([lambda w, f=first, s=second: f(w) - s(w)], clusters)
            rows.append(
                {
                    "scenario": scenario,
                    "breakdown": column,
                    "item_a": a,
                    "item_b": b,
                    "median_a": first(once),
                    "n_a": sizes[0],
                    "median_b": second(once),
                    "n_b": sizes[1],
                    "difference": first(once) - second(once),
                    "ci_low": low,
                    "ci_high": high,
                    "verdict": leave.direction(low, high, min(sizes)),
                }
            )
    return rows


def disclosure_rows(postings: pd.DataFrame, weights: np.ndarray) -> list[dict]:
    """Share of postings whose salary can enter the statistics, by role and source group."""
    rows = []
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings)]
        role, source = frame["role"].to_numpy(), frame["source_group"].to_numpy()
        groups = [("all", "", "", np.ones(len(frame), dtype=bool))]
        groups += [("role", r, "", role == r) for r in sorted(set(role))]
        groups += [("source_group", "", s, source == s) for s in sorted(set(source))]
        groups += [
            ("role_source_group", r, s, (role == r) & (source == s))
            for r in sorted(set(role))
            for s in sorted(set(source))
        ]
        for breakdown, name, group, member in groups:
            if member.sum() < common.MIN_N:
                continue
            members = frame[member]
            flags = members[["has_comparable_salary", "has_readable_salary"]].to_numpy(float)
            comparable, readable = cc.shares_of_flags(members, flags, weights)
            rows.append(
                {
                    "scenario": scenario,
                    "breakdown": breakdown,
                    "role": name,
                    "source_group": group,
                    **comparable,
                    "readable_count": readable["count"],
                    "readable_share": readable["share"],
                }
            )
    return rows


def main() -> None:
    out = config.RESULTS_DIR
    postings, _, _ = cc.load()
    common.write_csv(out / "c_salary_cells.csv", cell_rows(postings))
    common.write_csv(out / "c_salary_contrast.csv", contrast_rows(postings))
    common.write_csv(
        out / "c_salary_disclosure.csv", disclosure_rows(postings, cc.resamples(postings))
    )
    print(f"wrote c_salary_* to {out}")


if __name__ == "__main__":
    main()
