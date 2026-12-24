"""C2: which skills each Data/AI role mentions, and which tell the roles apart.

``python -m analysis.c_skills``

The denominator is the postings of the role that have requirements text.
"""

import numpy as np
import pandas as pd

from analysis import c_common as cc
from analysis import common
from vnjobs import config

CONTRASTS = (
    ("Data Analyst", "AI/ML Engineer"),
    ("Data Analyst", "Data Engineer"),
    ("AI/ML Engineer", "Data Engineer"),
)


def ranks(shares: pd.DataFrame) -> list[int | None]:
    """Rank by share among specific skills; generic ones are never ranked with them."""
    specific = shares[~shares.is_generic.astype(bool)]
    order = specific.sort_values(["share", "skill"], ascending=[False, True]).index
    position = {index: rank for rank, index in enumerate(order, start=1)}
    return [position.get(index) for index in shares.index]


def role_rows(
    postings: pd.DataFrame, skills: pd.DataFrame, names: pd.DataFrame, weights: np.ndarray
) -> list[dict]:
    rows = []
    listed = names["skill"].tolist()
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings) & postings.has_requirements]
        for group, members in cc.groups_of(frame):
            matrix = cc.skill_matrix(members, skills, listed)
            table = names.join(pd.DataFrame(cc.shares_of_flags(members, matrix, weights)))
            for rank, record in zip(ranks(table), table.to_dict("records"), strict=True):
                wilson_width = record["wilson_high"] - record["wilson_low"]
                company_width = record["company_high"] - record["company_low"]
                rows.append(
                    {
                        "scenario": scenario,
                        "group": group,
                        "skill": record["skill"],
                        "skill_group": record["skill_group"],
                        "is_generic": bool(record["is_generic"]),
                        "rank": rank,
                        **{k: record[k] for k in ("count", "n", "share")},
                        **{
                            k: record[k]
                            for k in ("wilson_low", "wilson_high", "company_low", "company_high")
                        },
                        "wider_interval": "company" if company_width > wilson_width else "wilson",
                    }
                )
    return rows


def contrast_rows(
    postings: pd.DataFrame, skills: pd.DataFrame, names: pd.DataFrame, weights: np.ndarray
) -> list[dict]:
    """Difference in share between two roles, companies resampled once for both."""
    rows = []
    listed = names["skill"].tolist()
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings) & postings.has_requirements]
        for role_a, role_b in CONTRASTS:
            sides = []
            for role in (role_a, role_b):
                members = frame[frame.role == role]
                cluster = members["cluster"].to_numpy()
                matrix = cc.skill_matrix(members, skills, listed)
                size = cc.draws(weights, cluster, np.ones((len(members), 1)))
                replicate = cc.ratio(cc.draws(weights, cluster, matrix), size)
                share = matrix.mean(axis=0) if len(members) else np.full(len(listed), np.nan)
                sides.append((len(members), share, replicate))
            (n_a, share_a, draws_a), (n_b, share_b, draws_b) = sides
            if min(n_a, n_b) < common.MIN_N:
                continue
            gaps = draws_a - draws_b
            for i, skill in enumerate(listed):
                low, high = cc.interval(gaps[:, i])
                rows.append(
                    {
                        "scenario": scenario,
                        "role_a": role_a,
                        "role_b": role_b,
                        "skill": skill,
                        "is_generic": bool(names["is_generic"].iloc[i]),
                        "share_a": float(share_a[i]),
                        "n_a": n_a,
                        "share_b": float(share_b[i]),
                        "n_b": n_b,
                        "difference": float(share_a[i] - share_b[i]),
                        "ci_low": low,
                        "ci_high": high,
                        "mentions": int(round(share_a[i] * n_a + share_b[i] * n_b)),
                        "verdict": cc.verdict(
                            low,
                            high,
                            min(n_a, n_b),
                            int(round(share_a[i] * n_a + share_b[i] * n_b)),
                        ),  # fmt: skip
                    }
                )
    return rows


def main() -> None:
    out = config.RESULTS_DIR
    postings, skills, _ = cc.load()
    names = cc.common_skills(postings, skills)
    weights = cc.resamples(postings)
    common.write_csv(out / "c_skills_by_role.csv", role_rows(postings, skills, names, weights))
    common.write_csv(out / "c_skills_contrast.csv", contrast_rows(postings, skills, names, weights))
    print(f"wrote c_skills_* to {out}")


if __name__ == "__main__":
    main()
