"""C5: which skills go with a higher stated salary, at the same role, experience and place.

``python -m analysis.c5_skill_premium``              results (about a minute)
``python -m analysis.c5_skill_premium --simulate``   checks on simulated salaries (minutes)

Everything below was fixed before any salary was compared across skills.

Sample: Data/AI postings, all source groups, 2025-2026, with a comparable salary AND a
requirements text. Without that text a skill that is missing is unknown, not absent. The
sample with every comparable salary is a sensitivity run.

Outcome: log of the monthly salary (geometric midpoint of the stated range).

Controls: role; experience band (six levels, "Không rõ" kept as its own level, "2 năm" is the
reference); place as Hà Nội / TP.HCM / elsewhere or unknown, a posting in n places giving 1/n
to each (six regions would leave four with a handful of postings); year; source group; and
log(1 + number of other specific skills listed), because a long list makes every skill more
likely. The run without that last control is a sensitivity run.

Skills: at least 30 postings with and 30 without it in the sample. Generic ones (AI, NoSQL) are
fitted the same way but reported apart and not counted in the multiple testing.

Main estimate: one skill at a time. All skills at once is reported next to it with variance
inflation factors; it answers a narrower question (at equal other skills) and is less stable.

Uncertainty: 95% percentile interval from resampling companies. Benjamini-Hochberg over all
specific skills examined. A skill is called associated only if the adjusted p is under 0.05 and
the interval excludes 0.

One change after the plan: the p value was first to be the t test with company-clustered
standard errors. On simulated salaries with no skill effect it found something in far more
than 5% of runs, while the bootstrap p value held the level, so the bootstrap p value decides.
The other is kept beside it; no skill passes with either.

These are associations in advertisements. Nothing here says what learning a skill does.
"""

import argparse
import warnings
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests

from analysis import c_common as cc
from analysis import common
from vnjobs import config

VALUE = "monthly_salary_million_vnd"
REPLICATES = 5000
SENSITIVITY_REPLICATES = 2000
ALPHA = 0.05
MIN_SALARY_VND = 1_000_000
MAX_RATIO = 20

ROLE_REFERENCE = "Data Analyst"
BAND_REFERENCE = "2 năm"
SOURCE_REFERENCE = "C"
HANOI, HCMC = "Hà Nội", "TP. Hồ Chí Minh"

HIGHER = "đi kèm lương cao hơn"
LOWER = "đi kèm lương thấp hơn"
UNSURE = "chưa đủ bằng chứng"

PLAN = {
    "sample": "Data/AI, current scope, comparable salary and requirements text",
    "outcome": "log monthly salary",
    "controls": [
        f"role (reference {ROLE_REFERENCE})",
        f"experience band, six levels (reference {BAND_REFERENCE})",
        "place: Hà Nội (reference), TP.HCM, elsewhere or unknown; 1/n over places",
        "year 2026",
        f"source group (reference {SOURCE_REFERENCE})",
        "log(1 + number of other specific skills)",
    ],
    "eligible_skill": "30+ postings with and 30+ without it; generic skills reported apart",
    "main_estimate": "one skill at a time",
    "interval": "95% percentile, companies resampled",
    "p_value": "bootstrap, companies resampled; clustered-standard-error t test beside it",
    "changed_after_simulation": (
        "p value: the clustered t test was planned first; it did not hold the false discovery "
        "rate on simulated salaries with no effect"
    ),
    "multiple_testing": "Benjamini-Hochberg over all specific skills examined, 0.05",
    "replicates": REPLICATES,
    "seed": common.SEED,
}


@dataclass(frozen=True)
class Design:
    """One sample ready for regression; rows are postings."""

    y: np.ndarray
    controls: pd.DataFrame  # without intercept, constant columns already removed
    skills: np.ndarray  # postings x skills, 0 or 1
    names: tuple[str, ...]
    generic: np.ndarray  # per skill
    listed: np.ndarray  # number of specific skills listed by the posting
    cluster: np.ndarray  # company codes, 0..G-1

    @property
    def n(self) -> int:
        return len(self.y)


# --- Data ----------------------------------------------------------------------------------


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Data/AI postings of the current scope with the stated salary ends, skills, places."""
    postings, skills, places = cc.load()
    with common.connect() as connection:
        stated = connection.execute(
            """
            select id, salary_min, salary_max, salary_currency
            from fact_postings
            where in_current_scope and is_data_ai
            order by id
            """
        ).df()
    merged = postings.merge(stated, on="id", how="left", validate="one_to_one")
    return merged, skills, places


def main_sample(postings: pd.DataFrame) -> pd.DataFrame:
    return postings[postings.has_comparable_salary & postings.has_requirements]


def plausible_range(frame: pd.DataFrame) -> pd.Series:
    """Lower end at least 1 million VND and upper end under 20 times the lower."""
    rate = np.where(frame["salary_currency"] == "USD", config.USD_TO_VND, 1)
    low = frame["salary_min"].astype(float)
    high = frame["salary_max"].astype(float)
    return (low * rate >= MIN_SALARY_VND) & (high / low < MAX_RATIO)


def place_shares(ids: pd.Series, places: pd.DataFrame) -> pd.DataFrame:
    """Weight of each posting in TP.HCM and outside the two large cities (incl. unknown)."""
    other = ~places["province"].isin([HANOI, HCMC])
    weights = pd.DataFrame(
        {
            "id": places["id"],
            "place_hcmc": places["weight"].where(places["province"] == HCMC, 0.0),
            "place_other": places["weight"].where(other, 0.0),
        }
    )
    return weights.groupby("id").sum().reindex(ids.to_numpy(), fill_value=0.0)


def control_columns(frame: pd.DataFrame, places: pd.DataFrame) -> pd.DataFrame:
    """Dummy columns of the controls; columns that do not vary in the frame are left out."""
    columns: dict[str, np.ndarray] = {}
    for column, prefix, reference in (
        ("role", "role", ROLE_REFERENCE),
        ("experience_band", "experience", BAND_REFERENCE),
        ("source_group", "source", SOURCE_REFERENCE),
    ):
        values = frame[column].to_numpy()
        levels = sorted(set(values))
        # Without the reference level in the frame, the first level takes its place.
        base = reference if reference in levels else levels[0]
        for level in levels:
            if level != base:
                columns[f"{prefix}={level}"] = (values == level).astype(float)
    shares = place_shares(frame["id"], places)
    columns["place_hcmc"] = shares["place_hcmc"].to_numpy()
    columns["place_other"] = shares["place_other"].to_numpy()
    columns["year_2026"] = (frame["year"].to_numpy() == 2026).astype(float)
    table = pd.DataFrame(columns, index=range(len(frame)))
    return table.loc[:, table.nunique() > 1]


def eligible(matrix: np.ndarray) -> np.ndarray:
    """Skills with 30+ postings on each side."""
    with_skill = matrix.sum(axis=0)
    return (with_skill >= common.MIN_N) & (len(matrix) - with_skill >= common.MIN_N)


def build_design(frame: pd.DataFrame, skills: pd.DataFrame, places: pd.DataFrame) -> Design:
    frame = frame.reset_index(drop=True)
    table = skills[["skill", "is_generic"]].drop_duplicates().sort_values("skill")
    names = table["skill"].tolist()
    generic = table["is_generic"].to_numpy(dtype=bool)
    matrix = cc.skill_matrix(frame, skills, names)
    keep = eligible(matrix)
    return Design(
        y=np.log(frame[VALUE].to_numpy(dtype=float)),
        controls=control_columns(frame, places),
        skills=matrix[:, keep],
        names=tuple(np.array(names, dtype=object)[keep]),
        generic=generic[keep],
        listed=matrix[:, ~generic].sum(axis=1),
        cluster=np.unique(frame["cluster"].to_numpy(), return_inverse=True)[1],
    )


# --- Estimation ----------------------------------------------------------------------------


def company_weights(clusters: int, replicates: int, seed: int = common.SEED) -> np.ndarray:
    """Replicates x companies: how often each company is drawn."""
    return np.stack(list(common.bootstrap_weights(clusters, replicates, seed))).astype(float)


def one_skill_matrix(design: Design, j: int, use_count: bool = True) -> np.ndarray:
    """Intercept, controls and, last, skill ``j``."""
    skill = design.skills[:, j]
    columns = [np.ones(design.n), design.controls.to_numpy()]
    if use_count:
        # The skill itself is left out of the count, or the two would overlap by construction.
        others = design.listed - (0 if design.generic[j] else skill)
        columns.append(np.log1p(others))
    return np.column_stack([*columns, skill])


def raw_matrix(design: Design, j: int) -> np.ndarray:
    """Intercept and skill: the difference of mean log salaries, nothing held equal."""
    return np.column_stack([np.ones(design.n), design.skills[:, j]])


def bootstrap_coefficients(
    x: np.ndarray, y: np.ndarray, cluster: np.ndarray, weights: np.ndarray
) -> np.ndarray:
    """Replicates x columns: least squares with each company repeated as often as drawn."""
    clusters, k = weights.shape[1], x.shape[1]
    xx = np.zeros((clusters, k, k))
    xy = np.zeros((clusters, k))
    np.add.at(xx, cluster, x[:, :, None] * x[:, None, :])
    np.add.at(xy, cluster, x * y[:, None])
    gram = (weights @ xx.reshape(clusters, -1)).reshape(-1, k, k)
    # The pseudo-inverse copes with a control level that a replicate happens not to draw.
    inverse = np.linalg.pinv(gram, rcond=1e-10, hermitian=True)
    return np.einsum("rij,rj->ri", inverse, weights @ xy)


def clustered_fit(x: np.ndarray, y: np.ndarray, cluster: np.ndarray):
    """OLS with company-clustered standard errors and t reference."""
    with warnings.catch_warnings():
        # The joint F test of the summary is not used and may be singular.
        warnings.simplefilter("ignore")
        return sm.OLS(y, x).fit(cov_type="cluster", cov_kwds={"groups": cluster}, use_t=True)


def bootstrap_p(replicates: np.ndarray) -> float:
    """Two-sided p value from the share of replicates on each side of zero."""
    finite = replicates[np.isfinite(replicates)]
    tail = min((finite <= 0).sum(), (finite >= 0).sum())
    return float(min(1.0, 2 * (tail + 1) / (len(finite) + 1)))


def percent(coefficient: float) -> float:
    return float(np.expm1(coefficient))


def estimate(x: np.ndarray, design: Design, weights: np.ndarray) -> dict:
    """The last column of ``x``: effect in percent, interval and both p values."""
    fit = clustered_fit(x, design.y, design.cluster)
    draws = bootstrap_coefficients(x, design.y, design.cluster, weights)[:, -1]
    low, high = common.percentile_interval(draws)
    return {
        "coefficient": float(fit.params[-1]),
        "difference": percent(fit.params[-1]),
        "ci_low": percent(low),
        "ci_high": percent(high),
        "p_cluster": float(fit.pvalues[-1]),
        "p_bootstrap": bootstrap_p(draws),
    }


def adjust(p_values: list[float]) -> list[float]:
    """Benjamini-Hochberg adjusted p values."""
    if not len(p_values):
        return []
    return multipletests(p_values, method="fdr_bh")[1].tolist()


def reading(adjusted: float | None, low: float, high: float) -> str:
    if adjusted is None or adjusted >= ALPHA or low <= 0 <= high:
        return UNSURE
    return HIGHER if low > 0 else LOWER


def with_adjustment(rows: list[dict]) -> list[dict]:
    """Adjust over the specific skills only; generic ones get no adjusted value."""
    family = [row for row in rows if not row["is_generic"]]
    by_cluster = dict(
        zip([r["skill"] for r in family], adjust([r["p_cluster"] for r in family]), strict=True)
    )
    by_boot = dict(
        zip([r["skill"] for r in family], adjust([r["p_bootstrap"] for r in family]), strict=True)
    )
    out = []
    for row in rows:
        adjusted = by_boot.get(row["skill"])
        out.append(
            {
                **row,
                "p_adjusted": adjusted,
                "p_cluster_adjusted": by_cluster.get(row["skill"]),
                "reading": reading(adjusted, row["ci_low"], row["ci_high"]),
            }
        )
    return out


def base_fields(design: Design, j: int) -> dict:
    mask = design.skills[:, j] > 0
    return {
        "skill": design.names[j],
        "is_generic": bool(design.generic[j]),
        "n_with": int(mask.sum()),
        "n_without": int((~mask).sum()),
        "companies_with": len(np.unique(design.cluster[mask])),
    }


def role_only_matrix(design: Design, j: int) -> np.ndarray:
    """Intercept, role and skill: how much of the raw difference goes with the role alone."""
    roles = design.controls.filter(like="role=").to_numpy()
    return np.column_stack([np.ones(design.n), roles, design.skills[:, j]])


def list_length_effect(design: Design, weights: np.ndarray) -> dict:
    """Salary difference between a long and a short skill list (the sample's quartiles)."""
    short, long = np.quantile(design.listed, [0.25, 0.75])
    x = np.column_stack([np.ones(design.n), design.controls.to_numpy(), np.log1p(design.listed)])
    slope = clustered_fit(x, design.y, design.cluster).params[-1]
    draws = bootstrap_coefficients(x, design.y, design.cluster, weights)[:, -1]
    low, high = common.percentile_interval(draws)
    step = np.log1p(long) - np.log1p(short)
    return {
        "skills_at_first_quartile": float(short),
        "skills_at_third_quartile": float(long),
        "difference": percent(slope * step),
        "ci_low": percent(low * step),
        "ci_high": percent(high * step),
    }


def skill_rows(design: Design, weights: np.ndarray) -> list[dict]:
    """Main table: one skill at a time, with the difference before any control."""
    rows = []
    for j in range(len(design.names)):
        raw = estimate(raw_matrix(design, j), design, weights)
        controlled = estimate(one_skill_matrix(design, j), design, weights)
        role_only = clustered_fit(role_only_matrix(design, j), design.y, design.cluster)
        rows.append(
            {
                **base_fields(design, j),
                "raw_difference": raw["difference"],
                "raw_ci_low": raw["ci_low"],
                "raw_ci_high": raw["ci_high"],
                "role_only_difference": percent(role_only.params[-1]),
                **controlled,
            }
        )
    return with_adjustment(rows)


def variance_inflation(x: np.ndarray) -> np.ndarray:
    """VIF of every column after the intercept: the diagonal of the inverse correlation."""
    return np.diag(np.linalg.pinv(np.corrcoef(x[:, 1:], rowvar=False)))


def joint_matrix(design: Design) -> tuple[np.ndarray, list[int]]:
    """All specific skills together, and the positions of their columns."""
    chosen = [j for j in range(len(design.names)) if not design.generic[j]]
    others = design.listed - design.skills[:, chosen].sum(axis=1)
    columns = np.column_stack(
        [np.ones(design.n), design.controls.to_numpy(), np.log1p(others), design.skills[:, chosen]]
    )
    return columns, chosen


def joint_rows(design: Design, weights: np.ndarray) -> list[dict]:
    x, chosen = joint_matrix(design)
    fit = clustered_fit(x, design.y, design.cluster)
    draws = bootstrap_coefficients(x, design.y, design.cluster, weights)
    inflation = variance_inflation(x)
    start = x.shape[1] - len(chosen)
    rows = []
    for offset, j in enumerate(chosen):
        column = start + offset
        low, high = common.percentile_interval(draws[:, column])
        rows.append(
            {
                **base_fields(design, j),
                "difference": percent(fit.params[column]),
                "ci_low": percent(low),
                "ci_high": percent(high),
                "p_cluster": float(fit.pvalues[column]),
                "p_bootstrap": bootstrap_p(draws[:, column]),
                "vif": float(inflation[column - 1]),
            }
        )
    return with_adjustment(rows)


# --- Sensitivity ---------------------------------------------------------------------------

Scenario = tuple[Callable[[pd.DataFrame], pd.Series], bool]

# name -> (rows kept from all Data/AI postings, whether the skill count is controlled)
SCENARIOS: dict[str, Scenario] = {
    "main": (lambda p: p.has_requirements, True),
    "no_skill_count": (lambda p: p.has_requirements, False),
    "with_postings_without_requirements": (lambda p: p.id.notna(), True),
    "drop_A": (lambda p: p.has_requirements & (p.source_group != "A"), True),
    "drop_B": (lambda p: p.has_requirements & (p.source_group != "B"), True),
    "drop_C": (lambda p: p.has_requirements & (p.source_group != "C"), True),
    "only_2026": (lambda p: p.has_requirements & (p.year == 2026), True),
    "only_data_analyst": (lambda p: p.has_requirements & (p.role == "Data Analyst"), True),
    "only_ai_ml_engineer": (lambda p: p.has_requirements & (p.role == "AI/ML Engineer"), True),
    "plausible_ranges": (lambda p: p.has_requirements & plausible_range(p), True),
    "one_per_company_title": (lambda p: p.has_requirements, True),
}


def scenario_frame(postings: pd.DataFrame, name: str) -> pd.DataFrame:
    keep, _ = SCENARIOS[name]
    frame = postings[postings.has_comparable_salary]
    frame = frame[keep(frame)]
    if name == "one_per_company_title":
        frame = frame[~frame.title_group.duplicated()]
    return frame


def sensitivity_rows(
    postings: pd.DataFrame,
    skills: pd.DataFrame,
    places: pd.DataFrame,
    examined: tuple[str, ...],
    replicates: int = SENSITIVITY_REPLICATES,
) -> list[dict]:
    """The skills of the main table again under each scenario that still has 30 a side."""
    rows = []
    for name, (_, use_count) in SCENARIOS.items():
        design = build_design(scenario_frame(postings, name), skills, places)
        weights = company_weights(int(design.cluster.max()) + 1, replicates)
        for j, skill in enumerate(design.names):
            if skill not in examined:
                continue
            found = estimate(one_skill_matrix(design, j, use_count), design, weights)
            rows.append(
                {
                    "scenario": name,
                    "n": design.n,
                    "skill": skill,
                    "n_with": int(design.skills[:, j].sum()),
                    "n_without": int(design.n - design.skills[:, j].sum()),
                    "difference": found["difference"],
                    "ci_low": found["ci_low"],
                    "ci_high": found["ci_high"],
                }
            )
    return rows


def stability_rows(main: list[dict], sensitivity: list[dict]) -> list[dict]:
    """For each skill: in how many scenarios it keeps the sign and excludes zero."""
    rows = []
    for row in main:
        others = [s for s in sensitivity if s["skill"] == row["skill"] and s["scenario"] != "main"]
        sign = np.sign(row["difference"])
        same = [s for s in others if np.sign(s["difference"]) == sign]
        clear = [s for s in same if s["ci_low"] > 0 or s["ci_high"] < 0]
        rows.append(
            {
                "skill": row["skill"],
                "reading": row["reading"],
                "scenarios": len(others),
                "same_sign": len(same),
                "same_sign_excluding_zero": len(clear),
                "flipped_in": "; ".join(s["scenario"] for s in others if s not in same),
                "includes_zero_in": "; ".join(s["scenario"] for s in same if s not in clear),
            }
        )
    return rows


# --- Summary -------------------------------------------------------------------------------


def summary(postings: pd.DataFrame, design: Design, rows: list[dict], joint: list[dict]) -> dict:
    specific = [r for r in rows if not r["is_generic"]]
    comparable = postings[postings.has_comparable_salary]
    listed_p = [r["p_cluster"] < ALPHA for r in specific]
    boot_p = [r["p_bootstrap"] < ALPHA for r in specific]
    return {
        "postings_data_ai": len(postings),
        "postings_comparable_salary": len(comparable),
        "postings_in_sample": design.n,
        "companies_in_sample": int(design.cluster.max()) + 1,
        "sample_by_role": main_sample(postings)["role"].value_counts().to_dict(),
        "sample_by_source": main_sample(postings)["source_group"].value_counts().to_dict(),
        "skills_examined": len(specific),
        "generic_examined": len(rows) - len(specific),
        "raw_interval_excludes_zero": sum(
            r["raw_ci_low"] > 0 or r["raw_ci_high"] < 0 for r in specific
        ),
        "controlled_interval_excludes_zero": sum(
            r["ci_low"] > 0 or r["ci_high"] < 0 for r in specific
        ),
        "nominal_p_under_alpha": sum(listed_p),
        "significant_after_adjustment": sum(r["reading"] != UNSURE for r in specific),
        "significant_after_adjustment_cluster_p": sum(
            r["p_cluster_adjusted"] < ALPHA for r in specific
        ),
        "smallest_adjusted_p": min(r["p_adjusted"] for r in specific),
        "p_methods_disagree_before_adjustment": sum(
            a != b for a, b in zip(listed_p, boot_p, strict=True)
        ),
        "joint_significant_after_adjustment": sum(r["reading"] != UNSURE for r in joint),
        "joint_max_vif": max(r["vif"] for r in joint),
        "joint_vif_over_5": sum(r["vif"] > 5 for r in joint),
    }


# --- Simulation ----------------------------------------------------------------------------

EFFECT = 0.15
COVERAGE_RUNS = 1000
NULL_RUNS = 500
NULL_BOOTSTRAP_RUNS = 300
CONFOUND_RUNS = 500
SIM_REPLICATES = 2000
COMPANY_SD, NOISE_SD, CONTROL_SD = 0.25, 0.35, 0.2


def simulate_salary(
    design: Design, control_effects: np.ndarray, extra: np.ndarray, rng: np.random.Generator
) -> Design:
    """Same postings, companies and skills; only the salary is made up.

    Company effects and a noise scale that differs between companies keep postings of one
    company alike, as the real data would.
    """
    clusters = int(design.cluster.max()) + 1
    company = rng.normal(0, COMPANY_SD, clusters)
    scale = NOISE_SD * rng.lognormal(0, 0.3, clusters)
    y = (
        2.8
        + design.controls.to_numpy() @ control_effects
        + extra
        + company[design.cluster]
        + rng.normal(0, 1, design.n) * scale[design.cluster]
    )
    return Design(**{**design.__dict__, "y": y})


def control_effects_for(design: Design, seed: int = common.SEED) -> np.ndarray:
    return np.random.default_rng(seed).normal(0, CONTROL_SD, design.controls.shape[1])


def specific_positions(design: Design) -> list[int]:
    return [j for j in range(len(design.names)) if not design.generic[j]]


def coverage_run(design: Design, runs: int, replicates: int, seed: int = common.SEED) -> dict:
    """One planted effect at a time, rotating over the skills: do the intervals cover it?"""
    rng = np.random.default_rng(seed + 1)
    gamma = control_effects_for(design, seed)
    positions = specific_positions(design)
    weights = company_weights(int(design.cluster.max()) + 1, replicates, seed)
    boot = cluster = 0
    for run in range(runs):
        j = positions[run % len(positions)]
        fake = simulate_salary(design, gamma, EFFECT * design.skills[:, j], rng)
        found = estimate(one_skill_matrix(fake, j), fake, weights)
        boot += found["ci_low"] <= percent(EFFECT) <= found["ci_high"]
        fit = clustered_fit(one_skill_matrix(fake, j), fake.y, fake.cluster)
        low, high = fit.conf_int()[-1]
        cluster += low <= EFFECT <= high
    return {
        "runs": runs,
        "bootstrap_coverage": boot / runs,
        "cluster_se_coverage": cluster / runs,
    }


def cluster_p_values(design: Design) -> list[float]:
    return [
        float(clustered_fit(one_skill_matrix(design, j), design.y, design.cluster).pvalues[-1])
        for j in specific_positions(design)
    ]


def false_discovery(found: int, runs: int) -> dict:
    low, high = common.wilson(found, runs)
    return {
        "false_discovery_rate": found / runs,
        "false_discovery_low": low,
        "false_discovery_high": high,
    }


def null_run(design: Design, runs: int, seed: int = common.SEED) -> dict:
    """No skill has any effect: how often does anything survive the adjustment?

    With every null hypothesis true, the false discovery rate is the share of runs with at
    least one discovery.
    """
    rng = np.random.default_rng(seed + 2)
    gamma = control_effects_for(design, seed)
    nothing = np.zeros(design.n)
    any_found = unadjusted = 0
    for _ in range(runs):
        p = np.array(cluster_p_values(simulate_salary(design, gamma, nothing, rng)))
        any_found += min(adjust(p.tolist())) < ALPHA
        unadjusted += (p < ALPHA).mean()
    return {
        "runs": runs,
        **false_discovery(int(any_found), runs),
        "unadjusted_rejection_rate": unadjusted / runs,
    }


def null_bootstrap_run(design: Design, runs: int, replicates: int, seed: int = common.SEED) -> dict:
    """The same check for the bootstrap p value."""
    rng = np.random.default_rng(seed + 3)
    gamma = control_effects_for(design, seed)
    weights = company_weights(int(design.cluster.max()) + 1, replicates, seed)
    nothing = np.zeros(design.n)
    any_found = unadjusted = 0
    for _ in range(runs):
        fake = simulate_salary(design, gamma, nothing, rng)
        p = np.array(
            [
                bootstrap_p(
                    bootstrap_coefficients(
                        one_skill_matrix(fake, j), fake.y, fake.cluster, weights
                    )[:, -1]
                )
                for j in specific_positions(fake)
            ]
        )
        any_found += min(adjust(p.tolist())) < ALPHA
        unadjusted += (p < ALPHA).mean()
    return {
        "runs": runs,
        **false_discovery(int(any_found), runs),
        "unadjusted_rejection_rate": unadjusted / runs,
    }


def rejects(x: np.ndarray, design: Design) -> bool:
    return bool(clustered_fit(x, design.y, design.cluster).pvalues[-1] < ALPHA)


def confounded_run(
    design: Design, skill: str, role: str, runs: int, seed: int = common.SEED
) -> dict:
    """The role pays more, the skill does nothing but is listed mostly by that role."""
    rng = np.random.default_rng(seed + 4)
    j = design.names.index(skill)
    in_role = design.controls[f"role={role}"].to_numpy()
    gamma = np.zeros(design.controls.shape[1])
    raw = controlled = 0
    for _ in range(runs):
        fake = simulate_salary(design, gamma, 0.35 * in_role, rng)
        raw += rejects(raw_matrix(fake, j), fake)
        controlled += rejects(one_skill_matrix(fake, j), fake)
    return {
        "runs": runs,
        "skill": skill,
        "role": role,
        "share_of_role_with_skill": float(design.skills[in_role == 1, j].mean()),
        "share_of_others_with_skill": float(design.skills[in_role == 0, j].mean()),
        "uncontrolled_rejection_rate": raw / runs,
        "controlled_rejection_rate": controlled / runs,
    }


def companion_run(
    design: Design, skill: str, companion: str, runs: int, seed: int = common.SEED
) -> dict:
    """``companion`` carries the effect; ``skill`` does nothing but is listed along with it."""
    rng = np.random.default_rng(seed + 5)
    j, other = design.names.index(skill), design.names.index(companion)
    gamma = control_effects_for(design, seed)
    one = joint = 0
    for _ in range(runs):
        fake = simulate_salary(design, gamma, EFFECT * design.skills[:, other], rng)
        one += rejects(one_skill_matrix(fake, j), fake)
        x, chosen = joint_matrix(fake)
        column = x.shape[1] - len(chosen) + chosen.index(j)
        joint += bool(clustered_fit(x, fake.y, fake.cluster).pvalues[column] < ALPHA)
    return {
        "runs": runs,
        "skill": skill,
        "companion": companion,
        "one_at_a_time_rejection_rate": one / runs,
        "all_at_once_rejection_rate": joint / runs,
    }


def most_tied_to_role(design: Design, role: str) -> str:
    """The specific skill whose share differs most between the role and the rest."""
    in_role = design.controls[f"role={role}"].to_numpy() == 1
    gap = design.skills[in_role].mean(axis=0) - design.skills[~in_role].mean(axis=0)
    return design.names[max(specific_positions(design), key=lambda j: gap[j])]


def most_correlated_pair(design: Design) -> tuple[str, str]:
    positions = specific_positions(design)
    matrix = np.corrcoef(design.skills[:, positions], rowvar=False)
    np.fill_diagonal(matrix, -1)
    a, b = np.unravel_index(np.argmax(matrix), matrix.shape)
    return design.names[positions[a]], design.names[positions[b]]


def simulations(design: Design) -> dict:
    role = "AI/ML Engineer"
    return {
        "settings": {
            "planted_effect_log": EFFECT,
            "company_sd": COMPANY_SD,
            "noise_sd": NOISE_SD,
            "replicates": SIM_REPLICATES,
            "n": design.n,
            "skills": len(specific_positions(design)),
            "seed": common.SEED,
        },
        "coverage": coverage_run(design, COVERAGE_RUNS, SIM_REPLICATES),
        "null": null_run(design, NULL_RUNS),
        "null_bootstrap_p": null_bootstrap_run(design, NULL_BOOTSTRAP_RUNS, SIM_REPLICATES),
        "role_confounding": confounded_run(
            design, most_tied_to_role(design, role), role, CONFOUND_RUNS
        ),
        "companion_skill": companion_run(design, *most_correlated_pair(design), CONFOUND_RUNS),
    }


# --- Run -----------------------------------------------------------------------------------


def write_results() -> None:
    out = config.RESULTS_DIR
    common.write_json(out / "c5_plan.json", PLAN)
    postings, skills, places = load()
    design = build_design(main_sample(postings), skills, places)
    weights = company_weights(int(design.cluster.max()) + 1, REPLICATES)
    rows = skill_rows(design, weights)
    joint = joint_rows(design, weights)
    examined = tuple(row["skill"] for row in rows)
    sensitivity = sensitivity_rows(postings, skills, places, examined)
    common.write_csv(out / "c5_skills.csv", rows)
    common.write_csv(out / "c5_joint.csv", joint)
    common.write_csv(out / "c5_sensitivity.csv", sensitivity)
    common.write_csv(out / "c5_stability.csv", stability_rows(rows, sensitivity))
    found = summary(postings, design, rows, joint)
    found["list_length"] = list_length_effect(design, weights)
    common.write_json(out / "c5_summary.json", found)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--simulate", action="store_true", help="run the simulated checks")
    if parser.parse_args().simulate:
        postings, skills, places = load()
        design = build_design(main_sample(postings), skills, places)
        common.write_json(config.RESULTS_DIR / "c5_simulation.json", simulations(design))
    else:
        write_results()
    print(f"wrote c5_* to {config.RESULTS_DIR}")


if __name__ == "__main__":
    main()
