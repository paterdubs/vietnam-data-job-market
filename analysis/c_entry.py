"""C6: postings open to newcomers, against all Data/AI postings.

``python -m analysis.c_entry``
"""

import numpy as np
import pandas as pd

from analysis import c_common as cc
from analysis import common
from vnjobs import config

ONE_YEAR = "1 năm"
COMPONENTS = (
    ("experience_field", "entry_from_experience"),
    ("title", "entry_from_title"),
    ("job_type", "entry_from_job_type"),
    ("text", "entry_from_text"),
)


def component_flags(frame: pd.DataFrame) -> tuple[list[tuple[str, str]], np.ndarray]:
    """For each sign: postings showing it, and postings showing only it."""
    signs = np.column_stack(
        [frame[column].fillna(False).astype(bool).to_numpy() for _, column in COMPONENTS]
    )
    alone = signs & (signs.sum(axis=1, keepdims=True) == 1)
    labels = [(name, kind) for kind in ("any", "only") for name, _ in COMPONENTS]
    return labels, np.column_stack([signs, alone]).astype(float)


def component_rows(postings: pd.DataFrame, weights: np.ndarray) -> list[dict]:
    rows = []
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings) & postings.is_entry_level]
        if len(frame) < common.MIN_N:
            continue
        labels, flags = component_flags(frame)
        for (component, kind), fields in zip(
            labels, cc.shares_of_flags(frame, flags, weights), strict=True
        ):
            rows.append({"scenario": scenario, "component": component, "kind": kind, **fields})
    return rows


def role_rows(postings: pd.DataFrame, weights: np.ndarray) -> list[dict]:
    """Newcomer share inside each role, and each role's part of the newcomer postings."""
    rows = []
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings)]
        entry = frame[frame.is_entry_level]
        for group, members in cc.groups_of(frame):
            flag = members[["is_entry_level"]].to_numpy(dtype=float)
            [fields] = cc.shares_of_flags(members, flag, weights)
            part = None
            if group != cc.ALL and len(entry) >= common.MIN_N:
                part = float((entry.role == group).mean())
            rows.append(
                {
                    "scenario": scenario,
                    "group": group,
                    **fields,
                    "role_share_of_entry": part,
                    "role_share_of_all": None if group == cc.ALL else len(members) / len(frame),
                }
            )
    return rows


def one_year_rows(postings: pd.DataFrame, weights: np.ndarray) -> list[dict]:
    """Newcomer share among the postings that ask for one year of experience.

    The market-wide figure for such postings comes mostly from one source and every industry,
    so it must not be read as the figure for Data/AI.
    """
    return role_rows(postings[postings.experience_band == ONE_YEAR], weights)


def skill_rows(
    postings: pd.DataFrame, skills: pd.DataFrame, names: pd.DataFrame, weights: np.ndarray
) -> list[dict]:
    """Skill shares of newcomer postings and of all postings, resampled together."""
    rows = []
    listed = names["skill"].tolist()
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings) & postings.has_requirements]
        for group, members in cc.groups_of(frame):
            entry = members["is_entry_level"].to_numpy(dtype=bool)
            if entry.sum() < common.MIN_N:
                continue
            cluster = members["cluster"].to_numpy()
            matrix = cc.skill_matrix(members, skills, listed)
            everyone = cc.ratio(
                cc.draws(weights, cluster, matrix),
                cc.draws(weights, cluster, np.ones((len(members), 1))),
            )
            newcomers = cc.ratio(
                cc.draws(weights, cluster, matrix * entry[:, None]),
                cc.draws(weights, cluster, entry[:, None].astype(float)),
            )
            gaps = newcomers - everyone
            hits, entry_hits = matrix.sum(axis=0), matrix[entry].sum(axis=0)
            table = names.assign(share=entry_hits / entry.sum())
            table = table[~table.is_generic.astype(bool)]
            order = table.sort_values(["share", "skill"], ascending=[False, True])["skill"]
            rank = {skill: position for position, skill in enumerate(order, start=1)}
            for i, skill in enumerate(listed):
                low, high = cc.interval(gaps[:, i])
                wilson_low, wilson_high = common.wilson(float(entry_hits[i]), int(entry.sum()))
                company_low, company_high = cc.interval(newcomers[:, i])
                share_entry = float(entry_hits[i] / entry.sum())
                share_all = float(hits[i] / len(members))
                rows.append(
                    {
                        "scenario": scenario,
                        "group": group,
                        "skill": skill,
                        "is_generic": bool(names["is_generic"].iloc[i]),
                        "rank_entry": rank.get(skill),
                        "count_entry": int(entry_hits[i]),
                        "n_entry": int(entry.sum()),
                        "share_entry": share_entry,
                        "entry_wilson_low": wilson_low,
                        "entry_wilson_high": wilson_high,
                        "entry_company_low": company_low,
                        "entry_company_high": company_high,
                        "count_all": int(hits[i]),
                        "n_all": len(members),
                        "share_all": share_all,
                        "difference": share_entry - share_all,
                        "ci_low": low,
                        "ci_high": high,
                        "verdict": cc.verdict(low, high, int(entry.sum()), int(hits[i])),
                    }
                )
    return rows


def main() -> None:
    out = config.RESULTS_DIR
    postings, skills, _ = cc.load()
    names = cc.common_skills(postings, skills)
    weights = cc.resamples(postings)
    common.write_csv(out / "c_entry_components.csv", component_rows(postings, weights))
    common.write_csv(out / "c_entry_by_role.csv", role_rows(postings, weights))
    common.write_csv(out / "c_entry_one_year.csv", one_year_rows(postings, weights))
    common.write_csv(out / "c_entry_skills.csv", skill_rows(postings, skills, names, weights))
    print(f"wrote c_entry_* to {out}")


if __name__ == "__main__":
    main()
