"""Shared loading and resampling for the Data/AI analyses (``analysis.c_*``).

Every script describes the current scope (all source groups, 2025-2026) of Data/AI postings.
Shares carry two intervals: Wilson, which treats postings as independent, and one from
resampling companies, because one company often posts many similar jobs.
"""

from collections.abc import Callable

import numpy as np
import pandas as pd

from analysis import a_leave_one_out as leave
from analysis import common

REPLICATES = 1000
ALL = "Tất cả Data/AI"
POOLED = "Các mục dưới 30 tin"

# Each scenario is a way of asking whether a result depends on one source or one year, or on
# the same advertisement being counted several times.
SCENARIOS: dict[str, Callable[[pd.DataFrame], pd.Series]] = {
    "all": lambda p: p.year.notna(),
    "drop_A": lambda p: p.source_group != "A",
    "drop_B": lambda p: p.source_group != "B",
    "drop_C": lambda p: p.source_group != "C",
    "only_2025": lambda p: p.year == 2025,
    "only_2026": lambda p: p.year == 2026,
    "one_per_company_title": lambda p: ~p.title_group.duplicated(),
}


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Data/AI postings of the current scope, their skills and their provinces."""
    scope = "select id from fact_postings where in_current_scope and is_data_ai"
    with common.connect() as connection:
        postings = connection.execute(
            """
            select
                facts.id, facts.year, facts.source_group, facts.role, facts.job_level,
                facts.industry_group, facts.experience_band, facts.has_requirements,
                facts.is_entry_level, facts.entry_from_experience, facts.entry_from_title,
                facts.entry_from_job_type, facts.entry_from_text, facts.has_comparable_salary,
                facts.salary_status = 'ok' as has_readable_salary,
                facts.monthly_salary_million_vnd, facts.company_key,
                -- A hash only: the title itself never leaves the database.
                md5(
                    coalesce(facts.company_key, 'posting:' || facts.id)
                    || '|' || lower(trim(coalesce(staged.job_title, '')))
                ) as title_group
            from fact_postings as facts
            inner join stg_postings as staged on facts.id = staged.id
            where facts.in_current_scope and facts.is_data_ai
            order by facts.id
            """
        ).df()
        skills = connection.execute(
            f"""
            select bridge.id, bridge.skill, dim.skill_group, dim.is_generic
            from bridge_posting_skill as bridge
            inner join dim_skill as dim on bridge.skill = dim.skill
            where bridge.id in ({scope})
            order by bridge.id, bridge.skill
            """
        ).df()
        places = connection.execute(
            f"""
            select id, province, weight from bridge_posting_province
            where id in ({scope}) order by id, province
            """
        ).df()
    return prepare(postings), skills, places


def prepare(postings: pd.DataFrame) -> pd.DataFrame:
    """Add the resampling cluster of each posting."""
    cluster = common.cluster_codes(postings["company_key"], postings["id"])
    return postings.assign(cluster=cluster).reset_index(drop=True)


def resamples(postings: pd.DataFrame) -> np.ndarray:
    """Replicates x companies: the same resamples serve every statistic."""
    clusters = int(postings["cluster"].max()) + 1
    return np.stack(list(common.bootstrap_weights(clusters, REPLICATES))).astype(float)


def draws(weights: np.ndarray, cluster: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Replicate totals of per-posting values (postings x measures)."""
    sums = np.zeros((weights.shape[1], values.shape[1]))
    np.add.at(sums, cluster, values)
    return weights @ sums


def ratio(numerator: np.ndarray, denominator: np.ndarray) -> np.ndarray:
    """Element-wise ratio; NaN where a replicate has no denominator."""
    numerator, denominator = np.broadcast_arrays(
        np.asarray(numerator, dtype=float), np.asarray(denominator, dtype=float)
    )
    out = np.full(numerator.shape, np.nan)
    np.divide(numerator, denominator, out=out, where=denominator != 0)
    return out


def interval(values: np.ndarray) -> tuple[float | None, float | None]:
    finite = values[np.isfinite(values)]
    return common.percentile_interval(finite) if len(finite) else (None, None)


def share_fields(hits: float, n: int, replicate_shares: np.ndarray) -> dict:
    """Share with both intervals."""
    wilson_low, wilson_high = common.wilson(hits, n) if n else (None, None)
    company_low, company_high = interval(replicate_shares)
    return {
        "count": hits,
        "n": n,
        "share": hits / n if n else None,
        "wilson_low": wilson_low,
        "wilson_high": wilson_high,
        "company_low": company_low,
        "company_high": company_high,
    }


def verdict(low: float, high: float, smallest_n: int, mentions: int) -> str:
    """Direction of a difference in skill share.

    A skill mentioned by fewer than 30 of the postings compared gives no direction, however
    narrow its interval: with no or few mentions, resampling understates the uncertainty.
    """
    if mentions < common.MIN_N:
        return leave.TOO_FEW
    return leave.direction(low, high, smallest_n)


def shares_of_flags(frame: pd.DataFrame, flags: np.ndarray, weights: np.ndarray) -> list[dict]:
    """Share of the frame's postings having each flag (postings x flags)."""
    cluster = frame["cluster"].to_numpy()
    n = len(frame)
    size = draws(weights, cluster, np.ones((n, 1)))
    hits = draws(weights, cluster, flags)
    replicate_shares = ratio(hits, size)
    totals = flags.sum(axis=0)
    return [share_fields(float(total), n, replicate_shares[:, i]) for i, total in enumerate(totals)]


def skill_matrix(frame: pd.DataFrame, skills: pd.DataFrame, names: list[str]) -> np.ndarray:
    """Postings x skills, 1.0 where the posting mentions the skill."""
    matrix = np.zeros((len(frame), len(names)))
    row = pd.Series(np.arange(len(frame)), index=frame["id"].to_numpy())
    column = pd.Series(np.arange(len(names)), index=names)
    found = skills[skills.id.isin(row.index) & skills.skill.isin(names)]
    matrix[row[found.id].to_numpy(), column[found.skill].to_numpy()] = 1.0
    return matrix


def common_skills(postings: pd.DataFrame, skills: pd.DataFrame) -> pd.DataFrame:
    """Skills found in 30+ Data/AI postings with requirements, by name."""
    ids = postings.loc[postings.has_requirements, "id"]
    found = skills[skills.id.isin(ids)]
    totals = found.groupby(["skill", "skill_group", "is_generic"]).size().rename("total")
    kept = totals[totals >= common.MIN_N].reset_index()
    return kept.sort_values("skill").reset_index(drop=True)


def roles_of(frame: pd.DataFrame) -> list[str]:
    """Roles with 30+ postings in the frame, most frequent first."""
    counts = frame.groupby("role").size().rename("n").reset_index()
    counts = counts[counts.n >= common.MIN_N].sort_values(["n", "role"], ascending=[False, True])
    return counts["role"].tolist()


def groups_of(frame: pd.DataFrame) -> list[tuple[str, pd.DataFrame]]:
    """All postings together, then each role with 30+ of them."""
    groups = [(ALL, frame)] if len(frame) >= common.MIN_N else []
    return groups + [(role, frame[frame.role == role]) for role in roles_of(frame)]
