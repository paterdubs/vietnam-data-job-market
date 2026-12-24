"""C3: skills mentioned together, with and without the effect of the role mix.

``python -m analysis.c_pairs``

``lift`` is how often two skills share a posting, against what two unrelated skills would
give. Over all roles together it is also high for two skills that merely belong to the same
job, so ``role_lift`` compares with what each role's own skill shares would give.
"""

from itertools import combinations

import numpy as np
import pandas as pd

from analysis import c_common as cc
from analysis import common
from vnjobs import config

BY_ROLE_ONLY = "có thể chỉ do cùng nghề"
TOGETHER = "đi cùng cả khi tính đến vị trí"
APART = "ít đi cùng hơn khi tính đến vị trí"
UNSURE = "chưa đủ bằng chứng đi cùng"
SELDOM = "ít đi cùng hơn so với ngẫu nhiên"


def verdict(low: float, high: float, role_low: float, role_high: float) -> str:
    """Read the pooled lift first, then the lift that accounts for the role mix."""
    if high < 1:
        return SELDOM
    if low <= 1:
        return UNSURE
    if role_low > 1:
        return TOGETHER
    return APART if role_high < 1 else BY_ROLE_ONLY


def expected_by_role(
    frame: pd.DataFrame,
    matrix: np.ndarray,
    weights: np.ndarray,
    first: np.ndarray,
    second: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Shared postings expected if, inside each role, the two skills were unrelated."""
    point = np.zeros(len(first))
    replicate = np.zeros((len(weights), len(first)))
    for role in sorted(frame["role"].unique()):
        member = (frame["role"] == role).to_numpy()
        cluster = frame["cluster"].to_numpy()[member]
        inside = matrix[member]
        totals = inside.sum(axis=0)
        point += totals[first] * totals[second] / member.sum()
        size = cc.draws(weights, cluster, np.ones((member.sum(), 1)))
        hits = cc.draws(weights, cluster, inside)
        replicate += np.nan_to_num(cc.ratio(hits[:, first] * hits[:, second], size))
    return point, replicate


def pair_rows(
    frame: pd.DataFrame,
    skills: pd.DataFrame,
    listed: list[str],
    weights: np.ndarray,
    by_role: bool,
) -> list[dict]:
    """Pairs sharing 30+ postings of the frame; ``by_role`` adds the role-adjusted lift."""
    matrix = cc.skill_matrix(frame, skills, listed)
    together = matrix.T @ matrix
    chosen = [
        (i, j) for i, j in combinations(range(len(listed)), 2) if together[i, j] >= common.MIN_N
    ]
    if not chosen:
        return []
    first, second = (np.array(side) for side in zip(*chosen, strict=True))
    cluster = frame["cluster"].to_numpy()
    n = len(frame)
    size = cc.draws(weights, cluster, np.ones((n, 1)))
    hits = cc.draws(weights, cluster, matrix)
    shared = cc.draws(weights, cluster, matrix[:, first] * matrix[:, second])
    lifts = cc.ratio(shared * size, hits[:, first] * hits[:, second])
    if by_role:
        expected, expected_draws = expected_by_role(frame, matrix, weights, first, second)
        role_lifts = cc.ratio(shared, expected_draws)

    rows = []
    totals = matrix.sum(axis=0)
    for k, (i, j) in enumerate(chosen):
        low, high = cc.interval(lifts[:, k])
        row = {
            "skill_a": listed[i],
            "skill_b": listed[j],
            "shared": int(together[i, j]),
            "n_a": int(totals[i]),
            "n_b": int(totals[j]),
            "n": n,
            "lift": float(together[i, j] * n / (totals[i] * totals[j])),
            "ci_low": low,
            "ci_high": high,
        }
        if by_role:
            role_low, role_high = cc.interval(role_lifts[:, k])
            row |= {
                "role_lift": float(together[i, j] / expected[k]),
                "role_ci_low": role_low,
                "role_ci_high": role_high,
                "verdict": verdict(low, high, role_low, role_high),
            }
        rows.append(row)
    return sorted(rows, key=lambda r: (-r["lift"], r["skill_a"], r["skill_b"]))


def main() -> None:
    out = config.RESULTS_DIR
    postings, skills, _ = cc.load()
    names = cc.common_skills(postings, skills)
    listed = names.loc[~names.is_generic.astype(bool), "skill"].tolist()
    weights = cc.resamples(postings)

    pooled_rows, role_rows = [], []
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings) & postings.has_requirements]
        pooled_rows += [
            {"scenario": scenario, **row}
            for row in pair_rows(frame, skills, listed, weights, by_role=True)
        ]
        for role in cc.roles_of(frame):
            members = frame[frame.role == role]
            role_rows += [
                {"scenario": scenario, "role": role, **row}
                for row in pair_rows(members, skills, listed, weights, by_role=False)
            ]
    common.write_csv(out / "c_pairs_all.csv", pooled_rows)
    common.write_csv(out / "c_pairs_by_role.csv", role_rows)
    print(f"wrote c_pairs_* to {out}")


if __name__ == "__main__":
    main()
