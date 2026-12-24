"""How much the roadmap depends on its choices. Run as ``python -m analysis.roadmap_sensitivity``.

Reads the warehouse read-only and writes ``reports/results/roadmap_*``. Only counts and skill
names are written. Timings are printed, not saved, so that reruns give the same files.
"""

import time
from itertools import combinations

import numpy as np
import pandas as pd

from analysis import c_common, common
from vnjobs import config, roadmap

ALL_ROLES = "Tất cả Data/AI"

# Chosen before looking at any result.
PROFILES = {
    "none": (),
    "excel": ("Excel",),
    "excel_sql": ("Excel", "SQL"),
    "python_sql": ("Python", "SQL"),
    "sql_powerbi_excel": ("SQL", "Power BI", "Excel"),
}

# Name -> (filter of the postings, arguments of the roadmap). The first one is the base.
SCENARIOS = {
    "base": (None, {}),
    "threshold_50": (None, {"threshold": 0.5}),
    "threshold_70": (None, {"threshold": 0.7}),
    "drop_C": (lambda p: p.source_group != "C", {}),
    "only_2026": (lambda p: p.year == 2026, {}),
    "min_skills_2": (None, {"min_skills": 2}),
    "min_skills_4": (None, {"min_skills": 4}),
    "count_generic": (None, {"count_generic": True}),
    "entry_only": (None, {"entry_only": True}),
    "min_gain_0": (None, {"min_gain_share": 0.0}),
    "min_gain_3": (None, {"min_gain_share": 0.03}),
    "min_gain_10": (None, {"min_gain_share": 0.10}),
}

# A wider set for adding up outcomes: nothing, each of these skills, and every pair of them.
_COMMON = (
    "Python",
    "SQL",
    "Excel",
    "Power BI",
    "Tableau",
    "Machine Learning",
    "AWS",
    "Java",
    "C++",
)
WIDE_PROFILES = ((), *((skill,) for skill in _COMMON), *combinations(_COMMON, 2))
HORIZONS = (3, 6)
LEVELS = (0.0, 0.03, roadmap.MIN_GAIN_SHARE, 0.10)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Current Data/AI postings in the roadmap's input shape, and the skill catalog."""
    postings, skills, _ = c_common.load()
    with common.connect() as connection:
        catalog = connection.execute("select skill, is_generic from dim_skill order by skill").df()
    lists = skills.groupby("id")["skill"].agg(list)
    postings = postings.assign(skills=[lists.get(posting_id, []) for posting_id in postings["id"]])
    columns = ["role", "is_entry_level", "skills", "source_group", "year", "cluster"]
    return postings[columns], catalog


def roles_with_enough(postings: pd.DataFrame, catalog: pd.DataFrame) -> list[str | None]:
    """All roles together (None), then each role with enough postings to suggest anything."""
    roles: list[str | None] = [None]
    for role in roadmap.ROLES:
        if len(roadmap.build_problem(postings, catalog, role).matrix) >= roadmap.MIN_POSTINGS:
            roles.append(role)
    return roles


def _step_fields(result: roadmap.Roadmap) -> dict:
    fields = {}
    for i in range(roadmap.STEPS):
        step = result.steps[i] if i < len(result.steps) else None
        for name in ("skill", "new_matches", "matches_after", "mentions", "basis"):
            fields[f"{name}_{i + 1}"] = None if step is None else getattr(step, name)
    return fields


def sensitivity(postings, catalog, roles) -> list[dict]:
    rows = []
    for role in roles:
        for profile, held in PROFILES.items():
            base: list[str] = []
            for scenario, (keep, arguments) in SCENARIOS.items():
                frame = postings if keep is None else postings[keep(postings)]
                result = roadmap.recommend(frame, catalog, held, role, **arguments)
                skills = [step.skill for step in result.steps]
                base = skills if scenario == "base" else base
                comparable = result.status == roadmap.OK
                rows.append(
                    {
                        "role": role or ALL_ROLES,
                        "profile": profile,
                        "scenario": scenario,
                        "status": result.status,
                        "n_postings": result.n_postings,
                        "n_matched": result.n_matched,
                        **_step_fields(result),
                        "same_first": skills[:1] == base[:1] if comparable else None,
                        "same_set": set(skills) == set(base) if comparable else None,
                    }
                )
    return rows


def stability(postings, catalog, roles) -> list[dict]:
    """How often the suggestion survives resampling whole companies."""
    weights = c_common.resamples(postings)
    cluster = postings["cluster"].to_numpy()
    rows = []
    for role in roles:
        problem = roadmap.build_problem(postings, catalog, role)
        required = roadmap.required_counts(problem.matrix.sum(axis=1), roadmap.THRESHOLD)
        drawn = weights[:, cluster[problem.rows]]
        for profile, held in PROFILES.items():
            have = roadmap.held_mask(problem, catalog, held)
            base = [step.skill for step in roadmap.greedy_path(problem, have, required)]
            paths = [
                [step.skill for step in roadmap.greedy_path(problem, have, required, row)]
                for row in drawn
            ]
            rows.append(
                {
                    "role": role or ALL_ROLES,
                    "profile": profile,
                    "n_postings": len(problem.matrix),
                    "replicates": len(paths),
                    "skill_1": base[0] if base else None,
                    "share_same_first": np.mean([path[:1] == base[:1] for path in paths]),
                    "share_same_set": np.mean([set(path) == set(base) for path in paths]),
                }
            )
    return rows


def best_triple_matches(problem, have, required) -> int:
    """Most postings that any three new skills can make fit, by trying every triple."""
    matrix = problem.matrix
    free = np.flatnonzero(problem.suggestible & ~have & matrix.any(axis=0))
    held = (matrix & have).sum(axis=1)
    best = int((held >= required).sum())
    for i, j in combinations(free, 2):
        rest = free[free > j]
        if not len(rest):
            continue
        with_pair = held + matrix[:, i] + matrix[:, j]
        counts = ((with_pair[:, None] + matrix[:, rest]) >= required[:, None]).sum(axis=0)
        best = max(best, int(counts.max()))
    return best


def baseline(postings, catalog, roles) -> list[dict]:
    """Against suggesting the three most mentioned skills the user lacks."""
    rows = []
    for role in roles:
        problem = roadmap.build_problem(postings, catalog, role)
        required = roadmap.required_counts(problem.matrix.sum(axis=1), roadmap.THRESHOLD)
        mentions = problem.matrix.sum(axis=0)
        ranked = np.lexsort((np.arange(len(problem.names)), -mentions))
        for profile, held in PROFILES.items():
            have = roadmap.held_mask(problem, catalog, held)
            path = roadmap.greedy_path(problem, have, required)
            popular = [i for i in ranked if problem.suggestible[i] and not have[i]][: roadmap.STEPS]
            with_popular = have.copy()
            with_popular[popular] = True
            names = [problem.names[i] for i in popular]
            skills = [step.skill for step in path]
            rows.append(
                {
                    "role": role or ALL_ROLES,
                    "profile": profile,
                    "n_postings": len(problem.matrix),
                    "n_matched": roadmap.matches(problem.matrix, have, required),
                    "roadmap": " > ".join(skills),
                    "popular": " > ".join(names),
                    "same_first": skills[:1] == names[:1],
                    "same_set": set(skills) == set(names),
                    "matches_roadmap": path[-1].matches_after if path else None,
                    "matches_popular": roadmap.matches(problem.matrix, with_popular, required),
                    "matches_best_triple": best_triple_matches(problem, have, required),
                }
            )
    return rows


def most_mentioned(problem, have, steps: int) -> np.ndarray:
    """The baseline: what is held plus the ``steps`` most mentioned skills not yet held."""
    ranked = np.lexsort((np.arange(len(problem.names)), -problem.matrix.sum(axis=0)))
    chosen = [i for i in ranked if problem.suggestible[i] and not have[i]][:steps]
    with_chosen = have.copy()
    with_chosen[chosen] = True
    return with_chosen


def horizons(postings, catalog, roles) -> list[dict]:
    """Postings fitting after 3 and 6 steps, added up over the wide set of profiles."""
    rows = []
    for role in roles:
        problem = roadmap.build_problem(postings, catalog, role)
        required = roadmap.required_counts(problem.matrix.sum(axis=1), roadmap.THRESHOLD)
        for steps in HORIZONS:
            totals: dict[str, list[int]] = {}
            for held in WIDE_PROFILES:
                have = roadmap.held_mask(problem, catalog, held)
                popular = most_mentioned(problem, have, steps)
                totals.setdefault("popular", []).append(
                    roadmap.matches(problem.matrix, popular, required)
                )
                for level in LEVELS:
                    path = roadmap.greedy_path(
                        problem, have, required, steps=steps, min_gain_share=level
                    )
                    reached = (
                        path[-1].matches_after
                        if path
                        else roadmap.matches(problem.matrix, have, required)
                    )
                    totals.setdefault(f"{level:.0%}", []).append(reached)
            for rule, reached in totals.items():
                against = np.subtract(reached, totals["popular"])
                rows.append(
                    {
                        "role": role or ALL_ROLES,
                        "steps": steps,
                        "rule": rule,
                        "profiles": len(reached),
                        "n_postings": len(problem.matrix),
                        "matches": sum(reached),
                        "above_popular": int((against > 0).sum()),
                        "equal_popular": int((against == 0).sum()),
                        "below_popular": int((against < 0).sum()),
                    }
                )
    return rows


def summary(postings, catalog, sensitivity_rows, stability_rows, baseline_rows) -> dict:
    counts = {}
    for role in (None, *roadmap.ROLES):
        counts[role or ALL_ROLES] = {
            "postings": int((postings.role == role).sum()) if role else len(postings),
            "considered": len(roadmap.build_problem(postings, catalog, role).matrix),
            "considered_entry": len(
                roadmap.build_problem(postings, catalog, role, entry_only=True).matrix
            ),
        }
    scenarios = {}
    for scenario in list(SCENARIOS)[1:]:
        rows = [
            r for r in sensitivity_rows if r["scenario"] == scenario and r["same_first"] is not None
        ]
        scenarios[scenario] = {
            "cases": len(rows),
            "same_first": sum(r["same_first"] for r in rows),
            "same_set": sum(r["same_set"] for r in rows),
        }
    firsts = [r["share_same_first"] for r in stability_rows]
    by_role = {}
    for role in dict.fromkeys(r["role"] for r in stability_rows):
        rows = [
            r
            for r in sensitivity_rows
            if r["role"] == role and r["scenario"] != "base" and r["same_first"] is not None
        ]
        shares = [r["share_same_first"] for r in stability_rows if r["role"] == role]
        by_role[role] = {
            "cases": len(rows),
            "same_first": sum(r["same_first"] for r in rows),
            "same_set": sum(r["same_set"] for r in rows),
            "bootstrap_first_min": float(min(shares)),
            "bootstrap_first_max": float(max(shares)),
        }
    return {
        "by_role": by_role,
        "scenarios": scenarios,
        "counts": counts,
        "stability": {
            "cases": len(firsts),
            "replicates": c_common.REPLICATES,
            "median_same_first": float(np.median(firsts)),
            "min_same_first": float(min(firsts)),
            "cases_at_least_80": sum(share >= 0.8 for share in firsts),
        },
        "baseline": {
            "cases": len(baseline_rows),
            "same_first": sum(r["same_first"] for r in baseline_rows),
            "same_set": sum(r["same_set"] for r in baseline_rows),
            "roadmap_more": sum(r["matches_roadmap"] > r["matches_popular"] for r in baseline_rows),
            "equal": sum(r["matches_roadmap"] == r["matches_popular"] for r in baseline_rows),
            "popular_more": sum(r["matches_roadmap"] < r["matches_popular"] for r in baseline_rows),
            "matches_roadmap": sum(r["matches_roadmap"] for r in baseline_rows),
            "matches_popular": sum(r["matches_popular"] for r in baseline_rows),
            "matches_best_triple": sum(r["matches_best_triple"] for r in baseline_rows),
        },
    }


def slowest_call(postings, catalog) -> float:
    """Longest of the calls the web page can make, in seconds."""
    longest = 0.0
    for role in (None, *roadmap.ROLES):
        for held in PROFILES.values():
            start = time.perf_counter()
            roadmap.recommend(postings, catalog, held, role)
            longest = max(longest, time.perf_counter() - start)
    return longest


def main() -> None:
    postings, catalog = load()
    roles = roles_with_enough(postings, catalog)
    sensitivity_rows = sensitivity(postings, catalog, roles)
    stability_rows = stability(postings, catalog, roles)
    baseline_rows = baseline(postings, catalog, roles)
    results = config.RESULTS_DIR
    common.write_csv(results / "roadmap_sensitivity.csv", sensitivity_rows)
    common.write_csv(results / "roadmap_stability.csv", stability_rows)
    common.write_csv(results / "roadmap_baseline.csv", baseline_rows)
    common.write_csv(results / "roadmap_horizons.csv", horizons(postings, catalog, roles))
    common.write_json(
        results / "roadmap_summary.json",
        summary(postings, catalog, sensitivity_rows, stability_rows, baseline_rows),
    )
    print(f"postings: {len(postings)}; slowest call: {slowest_call(postings, catalog):.3f} s")


if __name__ == "__main__":
    main()
