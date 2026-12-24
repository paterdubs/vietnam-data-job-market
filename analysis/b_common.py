"""Shared loading and resampling for the whole-market analyses (``analysis.b_*``).

Every comparison across years uses the trend scope only: source group A, 2022-2025, reposts
within a year removed. Each posting carries a weight per scenario, so that the same code answers
"does this hold if reposted titles count once, or the largest employers are left out".

Half a million postings are first reduced to counts per (company, value), so that resampling
companies stays fast.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import sparse

from analysis import a_leave_one_out as leave
from analysis import common

YEARS = (2022, 2023, 2024, 2025)
FIRST, LAST = YEARS[0], YEARS[-1]
POOLED = "2022-2025"
EXPECTED_POSTINGS = 484_159
REPLICATES = 1000
CHUNK = 100
TOP_COMPANY_SHARE = 0.01
TRIM = 0.1

BANDS = leave.BANDS


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Postings of the trend scope and their provinces."""
    with common.connect() as connection:
        postings = connection.execute(
            """
            select
                facts.id, facts.year, facts.company_key, facts.repost_count,
                facts.industry_group, facts.experience_band, facts.salary_status,
                facts.has_comparable_salary,
                facts.monthly_salary_million_vnd as geometric,
                case when facts.has_comparable_salary
                    then (facts.salary_min + facts.salary_max) / 2e6 end as arithmetic,
                facts.is_entry_level, facts.entry_from_experience, facts.entry_from_title,
                facts.entry_from_job_type, facts.entry_from_text,
                -- A hash only: the title itself never leaves the database.
                md5(
                    coalesce(facts.company_key, 'posting:' || facts.id)
                    || '|' || lower(trim(coalesce(staged.job_title, '')))
                ) as title_group
            from fact_postings as facts
            inner join stg_postings as staged on facts.id = staged.id
            where facts.in_trend_scope
            order by facts.id
            """
        ).df()
        places = connection.execute(
            """
            select bridge.id, bridge.province, bridge.weight
            from bridge_posting_province as bridge
            inner join fact_postings as facts on bridge.id = facts.id
            where facts.in_trend_scope
            order by bridge.id, bridge.province
            """
        ).df()
    if len(postings) != EXPECTED_POSTINGS:
        raise ValueError(f"trend scope holds {len(postings)} postings, not {EXPECTED_POSTINGS}")
    return prepare(postings), places


def prepare(postings: pd.DataFrame) -> pd.DataFrame:
    """Add the resampling cluster and one weight column per scenario."""
    cluster = common.cluster_codes(postings["company_key"], postings["id"])
    frame = postings.assign(cluster=cluster).reset_index(drop=True)
    return frame.assign(**{f"w_{name}": weights for name, weights in scenarios(frame).items()})


def scenarios(frame: pd.DataFrame) -> dict[str, np.ndarray]:
    """Weight of each posting under each way of counting."""
    everyone = np.ones(len(frame))
    # Once per year: a title advertised again in a later year still counts in that year.
    once = (~frame.duplicated(["year", "title_group"])).to_numpy(dtype=float)
    return {
        "all": everyone,
        "one_per_company_title": once,
        "drop_top_1pct": (~largest_companies(frame)).to_numpy(dtype=float),
        "with_reposts": frame["repost_count"].to_numpy(dtype=float),
    }


def largest_companies(frame: pd.DataFrame) -> pd.Series:
    """Postings of the 1% of companies with the most postings over the whole scope."""
    counts = frame["company_key"].dropna().value_counts()
    counts = counts.rename_axis("company").reset_index(name="n")
    counts = counts.sort_values(["n", "company"], ascending=[False, True])
    top = counts["company"].head(int(np.ceil(len(counts) * TOP_COMPANY_SHARE)))
    return frame["company_key"].isin(set(top))


SCENARIOS = ("all", "one_per_company_title", "drop_top_1pct", "with_reposts")


@dataclass
class Histogram:
    """Weighted counts per bin: as observed, and in every resample of companies."""

    point: np.ndarray  # bins
    draws: np.ndarray  # replicates x bins


class Resampler:
    """The same resamples of companies for every statistic."""

    def __init__(self, clusters: int, replicates: int = REPLICATES):
        self.clusters = clusters
        self.weights = np.empty((clusters, replicates), dtype=np.uint8)
        for i, drawn in enumerate(common.bootstrap_weights(clusters, replicates)):
            self.weights[:, i] = drawn

    def histogram(
        self, cluster: np.ndarray, codes: np.ndarray, bins: int, weight: np.ndarray
    ) -> Histogram:
        """Total weight per bin code."""
        # Only the companies present: most cells hold a small part of them.
        present, row = np.unique(cluster, return_inverse=True)
        table = sparse.csr_matrix((weight.astype(float), (codes, row)), shape=(bins, len(present)))
        drawn = self.weights[present]
        parts = [
            table @ drawn[:, start : start + CHUNK].astype(float)
            for start in range(0, drawn.shape[1], CHUNK)
        ]
        point = np.bincount(codes, weights=weight, minlength=bins)
        return Histogram(point, np.hstack(parts).T)


def quantile(counts: np.ndarray, levels: np.ndarray, q: float) -> np.ndarray:
    """Quantile of sorted levels repeated by their counts (last axis), linear interpolation.

    Counts must be whole numbers; the result equals the quantile of the expanded list.
    """
    cumulative = np.cumsum(counts, axis=-1)
    total = cumulative[..., -1]
    position = np.clip(total - 1, 0, None) * q
    below, fraction = np.floor(position), position - np.floor(position)

    def value(rank):
        index = (cumulative <= rank[..., None]).sum(axis=-1)
        return levels[np.minimum(index, len(levels) - 1)]

    low = value(below)
    high = value(np.minimum(below + 1, np.clip(total - 1, 0, None)))
    return np.where(total > 0, low + fraction * (high - low), np.nan)


def trimmed_mean(counts: np.ndarray, values: np.ndarray, trim: float = TRIM) -> np.ndarray:
    """Mean of the sorted values after cutting the same share of the weight at both ends."""
    cumulative = np.cumsum(counts, axis=-1)
    total = cumulative[..., -1:]
    low, high = total * trim, total * (1 - trim)
    kept = np.clip(np.minimum(cumulative, high) - np.maximum(cumulative - counts, low), 0, None)
    size = kept.sum(axis=-1)
    out = np.full(size.shape, np.nan)
    np.divide(kept @ values, size, out=out, where=size > 0)
    return out


def ratio(numerator: np.ndarray, denominator: np.ndarray) -> np.ndarray:
    """Element-wise ratio; NaN where there is no denominator."""
    numerator, denominator = np.broadcast_arrays(
        np.asarray(numerator, dtype=float), np.asarray(denominator, dtype=float)
    )
    out = np.full(numerator.shape, np.nan)
    np.divide(numerator, denominator, out=out, where=denominator != 0)
    return out


def interval(values: np.ndarray) -> tuple[float | None, float | None]:
    finite = values[np.isfinite(values)]
    return common.percentile_interval(finite) if len(finite) else (None, None)


@dataclass
class Share:
    """A share with its replicates; n is the weighted number of postings behind it."""

    count: float
    n: float
    value: float
    draws: np.ndarray

    def fields(self) -> dict:
        low, high = interval(self.draws)
        return {
            "count": self.count,
            "n": int(round(self.n)),
            "share": self.value,
            "ci_low": low,
            "ci_high": high,
        }


def share(resampler: Resampler, frame: pd.DataFrame, flag, member, weight: str) -> Share:
    """Share of the member postings having the flag."""
    rows = np.asarray(member, dtype=bool)
    hit = np.asarray(flag, dtype=bool)[rows].astype(int)
    counts = resampler.histogram(
        frame["cluster"].to_numpy()[rows], hit, 2, frame[weight].to_numpy()[rows]
    )
    size, hits = counts.point.sum(), counts.point[1]
    value = float(hits / size) if size else float("nan")
    return Share(float(hits), float(size), value, ratio(counts.draws[:, 1], counts.draws.sum(1)))


def change_row(start: Share, end: Share) -> dict:
    """Difference of two shares, 2025 minus 2022 in the callers."""
    low, high = interval(end.draws - start.draws)
    return {
        "value_2022": start.value,
        "value_2025": end.value,
        "difference": end.value - start.value,
        "ci_low": low,
        "ci_high": high,
        "n_2022": int(round(start.n)),
        "n_2025": int(round(end.n)),
        "verdict": leave.direction(low, high, int(min(start.n, end.n))),
    }


@dataclass
class Salaries:
    """Histogram of salary levels of one set of postings."""

    levels: np.ndarray
    counts: Histogram

    @property
    def n(self) -> int:
        return int(round(self.counts.point.sum()))

    def statistic(self, name: str) -> tuple[float, np.ndarray]:
        """Value and replicates of one statistic, in million VND per month."""
        point, draws = self.counts.point, self.counts.draws
        if name in ("p25", "median", "p75"):
            q = {"p25": 0.25, "median": 0.5, "p75": 0.75}[name]
            return (
                float(quantile(point, self.levels, q)),
                quantile(draws, self.levels, q),
            )
        # Both means are geometric: taken on logarithms, as salaries are skewed (J7).
        logs, trim = np.log(self.levels), TRIM if name == "trimmed_mean" else 0.0
        return (
            float(np.exp(trimmed_mean(point, logs, trim))),
            np.exp(trimmed_mean(draws, logs, trim)),
        )


def salaries(
    resampler: Resampler, frame: pd.DataFrame, column: str, member, weight: str
) -> Salaries:
    """Salaries of the member postings that have one."""
    values = frame[column].to_numpy(dtype=float)
    weights = frame[weight].to_numpy()
    rows = np.asarray(member, dtype=bool) & np.isfinite(values) & (weights > 0)
    levels, codes = np.unique(values[rows].round(6), return_inverse=True)
    if not len(levels):
        raise ValueError("no salary among the postings asked for")
    counts = resampler.histogram(
        frame["cluster"].to_numpy()[rows], codes, len(levels), weights[rows]
    )
    return Salaries(levels, counts)
