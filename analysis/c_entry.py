"""C6: postings open to newcomers, against all Data/AI postings.

``python -m analysis.c_entry``
"""

import numpy as np
import pandas as pd

from analysis import c_common as cc
from analysis import common
from vnjobs import config

ONE_YEAR = "1 năm"
# One source at a time, because the newcomer share of such postings differs widely by source:
# A is the source of the trend scope, C holds most current Data/AI postings.
ONE_YEAR_SOURCES = (("A", "2022-2025"), ("C", "2025-2026"))
# How "open to newcomers" is counted: the sentence in the text alone, or every sign of the
# posting (title and job type too). Data/AI against the whole market can turn around with it.
COUNTINGS = (("text", "entry_from_text"), ("all_signals", "is_entry_level"))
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
    """Newcomer share among the postings that ask for exactly one year of experience.

    The market-wide figure for such postings comes mostly from one source and every industry,
    so it must not be read as the figure for Data/AI. A band such as "1 - 2 năm" also falls in
    the one-year band but its text is never read, so it would count as closed; it is left out.
    """
    read = (postings.experience_band == ONE_YEAR) & postings.entry_from_text.notna()
    return role_rows(postings[read], weights)


def load_one_year() -> pd.DataFrame:
    """Every industry: the one-year postings of ``ONE_YEAR_SOURCES`` whose text was read."""
    with common.connect() as connection:
        return connection.execute(
            """
            select id, company_key, source_group, is_data_ai, entry_from_text, is_entry_level
            from fact_postings
            where experience_band = $band and entry_from_text is not null
                and (
                    (source_group = 'A' and in_trend_scope)
                    or (source_group = 'C' and in_current_scope)
                )
            order by id
            """,
            {"band": ONE_YEAR},
        ).df()


def one_year_source_rows(postings: pd.DataFrame) -> list[dict]:
    """Share open to newcomers under both ways of counting, every industry against Data/AI.

    Every row of one source and scope has the same postings behind it: those whose text was
    read. A scope under 30 postings is left out.
    """
    rows = []
    columns = [column for _, column in COUNTINGS]
    for source, period in ONE_YEAR_SOURCES:
        of_source = postings[postings.source_group == source]
        scopes = (("all", of_source), ("data_ai", of_source[of_source.is_data_ai.astype(bool)]))
        for scope, members in scopes:
            if len(members) < common.MIN_N:
                continue
            frame = cc.prepare(members)
            flags = frame[columns].to_numpy(dtype=float)
            shares = cc.shares_of_flags(frame, flags, cc.resamples(frame))
            for (counting, _), fields in zip(COUNTINGS, shares, strict=True):
                key = {"scope": scope, "source_group": source, "period": period}
                rows.append({**key, "counting": counting, **fields})
    return rows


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
    by_source = one_year_source_rows(load_one_year())
    common.write_csv(out / "c_entry_one_year_by_source.csv", by_source)
    common.write_csv(out / "c_entry_skills.csv", skill_rows(postings, skills, names, weights))
    print(f"wrote c_entry_* to {out}")


if __name__ == "__main__":
    main()
