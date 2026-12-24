"""The skill and salary regression on made-up postings, and the notes against the saved files.

The warehouse is never needed.
"""

import csv
import json
import re
import sys
from functools import lru_cache

import numpy as np
import pandas as pd
import pytest

from vnjobs import config

sys.path.insert(0, str(config.PROJECT_ROOT))

from analysis import c5_skill_premium as premium  # noqa: E402

HANOI, HCMC = "Hà Nội", "TP. Hồ Chí Minh"


def frame_of(n: int, **columns) -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "id": range(n),
            "year": 2026,
            "source_group": "C",
            "role": "Data Analyst",
            "experience_band": "2 năm",
            "cluster": range(n),
            premium.VALUE: 15.0,
        }
    )
    return frame.assign(**columns)


def skill_table(generic: tuple[str, ...] = (), **members) -> pd.DataFrame:
    rows = [(i, name, name in generic) for name, ids in members.items() for i in ids]
    return pd.DataFrame(rows, columns=["id", "skill", "is_generic"])


def place_table(provinces: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"id": range(len(provinces)), "province": provinces, "weight": 1.0})


def made_up_design(n: int = 300, seed: int = 7) -> premium.Design:
    """Two roles, uneven companies, one skill tied to one role and others spread evenly.

    Companies are shaped like those of the job data: many with one or two postings and the
    largest with well under a tenth of all. With one company holding a large part of the
    postings the clustered standard errors are too small.
    """
    rng = np.random.default_rng(seed)
    role = np.where(rng.random(n) < 0.5, "AI/ML Engineer", "Data Analyst")
    band = rng.choice(["1 năm", "2 năm", "3-4 năm"], n)
    company = rng.integers(0, 250, n)
    company[:20], company[20:30] = 250, 251
    company = np.unique(company, return_inverse=True)[1]
    frame = frame_of(n, role=role, experience_band=band, cluster=company)
    chance = {
        "Tied": np.where(role == "AI/ML Engineer", 0.7, 0.1),
        "Even": np.full(n, 0.4),
        "Rare": np.full(n, 0.2),
        "Plain": np.full(n, 0.5),
    }
    members = {name: np.flatnonzero(rng.random(n) < p) for name, p in chance.items()}
    places = place_table(list(rng.choice([HANOI, HCMC], n)))
    return premium.build_design(frame, skill_table(**members), places)


# --- Building the sample ------------------------------------------------------------------


def test_a_skill_needs_30_postings_on_each_side():
    matrix = np.zeros((100, 4))
    for column, count in enumerate([29, 30, 70, 71]):
        matrix[:count, column] = 1

    assert premium.eligible(matrix).tolist() == [False, True, True, False]


def test_a_posting_in_two_places_gives_half_to_each_and_unknown_counts_as_elsewhere():
    places = pd.DataFrame(
        {
            "id": [1, 1, 2, 3],
            "province": [HANOI, HCMC, "unknown", HANOI],
            "weight": [0.5, 0.5, 1.0, 1.0],
        }
    )

    shares = premium.place_shares(pd.Series([1, 2, 3]), places)

    assert shares["place_hcmc"].tolist() == [0.5, 0.0, 0.0]
    assert shares["place_other"].tolist() == [0.0, 1.0, 0.0]


def test_controls_drop_the_reference_level_and_whatever_does_not_vary():
    frame = frame_of(4, experience_band=["2 năm", "2 năm", "Không rõ", "1 năm"])

    table = premium.control_columns(frame, place_table([HANOI] * 4))

    assert list(table.columns) == ["experience=1 năm", "experience=Không rõ"]


def test_the_count_control_leaves_out_the_skill_being_tested():
    frame = frame_of(80)
    skills = skill_table(generic=("AI",), SQL=range(40), R=range(60), AI=range(30, 70))
    design = premium.build_design(frame, skills, place_table([HANOI] * 80))
    listed = skills[skills.skill != "AI"].groupby("id").size().reindex(range(80), fill_value=0)

    assert design.listed.tolist() == listed.tolist()
    j = design.names.index("SQL")
    matrix = premium.one_skill_matrix(design, j)
    assert matrix[:, -2] == pytest.approx(np.log1p(listed.to_numpy() - design.skills[:, j]))
    generic = premium.one_skill_matrix(design, design.names.index("AI"))
    assert generic[:, -2] == pytest.approx(np.log1p(listed.to_numpy()))


def test_implausible_ranges_are_read_in_dong():
    frame = pd.DataFrame(
        {
            "salary_min": [999_999, 1_000_000, 2_000_000, 500],
            "salary_max": [2_000_000, 19_000_000, 40_000_000, 900],
            "salary_currency": ["VND", "VND", "VND", "USD"],
        }
    )

    assert premium.plausible_range(frame).tolist() == [False, True, False, True]


# --- Estimation ---------------------------------------------------------------------------


def test_a_replicate_equals_a_fit_with_each_company_repeated():
    design = made_up_design(120)
    x = premium.one_skill_matrix(design, 1)
    weights = premium.company_weights(int(design.cluster.max()) + 1, 3)

    found = premium.bootstrap_coefficients(x, design.y + x[:, -1], design.cluster, weights)

    repeated = np.repeat(np.arange(design.n), weights[2][design.cluster].astype(int))
    expected = np.linalg.lstsq(x[repeated], (design.y + x[:, -1])[repeated], rcond=None)[0]
    assert found[2] == pytest.approx(expected)


def test_adjusted_p_values_follow_benjamini_hochberg():
    expected = [0.04, 4 * 0.04 / 3, 4 * 0.04 / 3, 0.5]

    assert premium.adjust([0.01, 0.04, 0.03, 0.5]) == pytest.approx(expected)


def test_a_direction_needs_both_the_adjusted_p_and_the_interval():
    assert premium.reading(0.01, 0.02, 0.2) == premium.HIGHER
    assert premium.reading(0.01, -0.2, -0.02) == premium.LOWER
    assert premium.reading(0.06, 0.02, 0.2) == premium.UNSURE
    assert premium.reading(0.01, -0.02, 0.2) == premium.UNSURE
    assert premium.reading(None, 0.02, 0.2) == premium.UNSURE


def test_generic_skills_are_left_out_of_the_adjustment():
    rows = [
        {"skill": s, "is_generic": g, "p_cluster": p, "p_bootstrap": p, "ci_low": 1, "ci_high": 2}
        for s, g, p in [("SQL", False, 0.04), ("AI", True, 0.001)]
    ]

    sql, ai = premium.with_adjustment(rows)

    assert sql["p_adjusted"] == pytest.approx(0.04)
    assert (ai["p_adjusted"], ai["reading"]) == (None, premium.UNSURE)


# --- Simulated salaries with a known answer -----------------------------------------------


def test_intervals_cover_a_planted_effect_about_95_percent_of_the_time():
    found = premium.coverage_run(made_up_design(), runs=200, replicates=400)

    assert 0.90 <= found["bootstrap_coverage"] <= 0.99
    assert 0.90 <= found["cluster_se_coverage"] <= 0.99


def test_without_any_effect_the_adjusted_tests_rarely_find_one():
    found = premium.null_run(made_up_design(), runs=100)

    assert found["false_discovery_rate"] <= 0.10
    assert found["unadjusted_rejection_rate"] <= 0.10


def test_a_skill_that_only_goes_with_a_well_paid_role_vanishes_once_role_is_held():
    found = premium.confounded_run(made_up_design(), "Tied", "AI/ML Engineer", runs=100)

    assert found["uncontrolled_rejection_rate"] >= 0.90
    assert found["controlled_rejection_rate"] <= 0.12


# --- The saved results --------------------------------------------------------------------


@lru_cache
def table(name: str) -> tuple[dict, ...]:
    with (config.RESULTS_DIR / name).open(encoding="utf-8", newline="") as handle:
        return tuple(csv.DictReader(handle))


def saved(name: str) -> dict:
    return json.loads((config.RESULTS_DIR / name).read_text(encoding="utf-8"))


def test_the_saved_adjustment_and_readings_follow_from_the_saved_p_values():
    for name in ("c5_skills.csv", "c5_joint.csv"):
        family = [row for row in table(name) if row["is_generic"] == "False"]
        for raw, adjusted in (
            ("p_bootstrap", "p_adjusted"),
            ("p_cluster", "p_cluster_adjusted"),
        ):
            expected = premium.adjust([float(row[raw]) for row in family])
            found = [float(row[adjusted]) for row in family]
            assert found == pytest.approx(expected, abs=1e-4)
        for row in family:
            assert row["reading"] == premium.reading(
                float(row["p_adjusted"]), float(row["ci_low"]), float(row["ci_high"])
            )


# --- The notes against the saved results --------------------------------------------------

NOTES = config.RESULTS_DIR / "c5_notes.md"
FREQUENT = ("Machine Learning", "Python", "SQL", "AWS", "Power BI", "Excel")


def notes() -> str:
    return NOTES.read_text(encoding="utf-8")


def decimal(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def pct(value: str | float) -> str:
    return decimal(100 * float(value)) + "%"


def skill(name: str, file: str = "c5_skills.csv") -> dict:
    [row] = [r for r in table(file) if r["skill"] == name]
    return row


def test_the_main_table_has_the_stated_rows_with_their_saved_numbers():
    specific = [r for r in table("c5_skills.csv") if r["is_generic"] == "False"]
    top = sorted(specific, key=lambda r: -float(r["difference"]))[:10]
    wanted = {r["skill"] for r in top} | set(FREQUENT)
    body = notes().split("## Bảng chính")[1].split("## Vì sao")[0]
    found = {}
    for line in body.splitlines():
        if line.startswith("| ") and not line.startswith("| Kỹ năng"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            found[cells[0]] = cells[1:]

    assert set(found) == wanted
    for name, cells in found.items():
        row = skill(name)
        assert cells == [
            f"{row['n_with']} / {row['n_without']}",
            pct(row["raw_difference"]),
            pct(row["difference"]),
            f"{pct(row['ci_low'])} đến {pct(row['ci_high'])}",
            decimal(float(row["p_adjusted"]), 3),
            row["reading"],
        ], name


def test_the_headline_counts_are_the_saved_ones():
    found, text = saved("c5_summary.json"), notes()

    assert f"Xét {found['skills_examined']} kỹ năng" in text
    assert f"**{found['significant_after_adjustment']} kỹ năng** còn ý nghĩa" in text
    assert f"nhỏ nhất là {decimal(found['smallest_adjusted_p'], 3)}" in text
    assert f"{found['raw_interval_excludes_zero']} trên {found['skills_examined']} kỹ năng" in text
    assert f"còn {found['controlled_interval_excludes_zero']}: **NLP** và **LLM**" in text
    clear = {
        r["skill"]
        for r in table("c5_skills.csv")
        if r["is_generic"] == "False" and (float(r["ci_low"]) > 0 or float(r["ci_high"]) < 0)
    }
    assert clear == {"NLP", "LLM"}
    for key in ("postings_data_ai", "postings_comparable_salary", "postings_in_sample"):
        assert f"{found[key]} tin" in text


def test_the_robustness_statements_match_the_scenarios():
    text = notes()
    for name in ("NLP", "LLM"):
        row = skill(name, "c5_stability.csv")
        assert row["same_sign"] == row["scenarios"] == "8"
        assert f"khoảng không chứa 0 ở {row['same_sign_excluding_zero']}" in text
    rows = table("c5_sensitivity.csv")

    def scenario(name: str) -> list[dict]:
        return [r for r in rows if r["scenario"] == name]

    def clear(found: list[dict]) -> list[str]:
        return [r["skill"] for r in found if float(r["ci_low"]) > 0 or float(r["ci_high"]) < 0]

    analysts, engineers = scenario("only_data_analyst"), scenario("only_ai_ml_engineer")
    assert clear(analysts) == ["Python"]
    assert f"1 trong {len(analysts)} kỹ năng" in text
    assert clear(engineers) == []
    assert f"của {len(engineers)} kỹ năng tách khỏi 0" in text
    everyone = scenario("with_postings_without_requirements")
    assert f"thì {len(clear(everyone))} khoảng không chứa 0" in text


def test_the_simulation_table_shows_the_saved_rates():
    found, text = saved("c5_simulation.json"), notes()

    assert f"| {found['coverage']['runs']} | {pct(found['coverage']['bootstrap_coverage'])}" in text
    for key in ("null_bootstrap_p", "null"):
        row = found[key]
        assert (
            f"| {row['runs']} | {pct(row['false_discovery_rate'])} (khoảng "
            f"{pct(row['false_discovery_low'])} đến {pct(row['false_discovery_high'])})"
        ) in text
    for value in (
        found["role_confounding"]["uncontrolled_rejection_rate"],
        found["role_confounding"]["controlled_rejection_rate"],
        found["companion_skill"]["one_at_a_time_rejection_rate"],
        found["companion_skill"]["all_at_once_rejection_rate"],
    ):
        assert f"| {pct(value)} |" in text


def test_every_number_in_the_notes_comes_from_the_result_files():
    values: list[float] = []

    def collect(item) -> None:
        if isinstance(item, dict):
            for inner in item.values():
                collect(inner)
        elif isinstance(item, int | float):
            values.append(float(item))
        elif isinstance(item, str):
            try:
                values.append(float(item))
            except ValueError:
                pass

    for path in sorted(config.RESULTS_DIR.glob("c5_*.json")):
        collect(saved(path.name))
    for path in sorted(config.RESULTS_DIR.glob("c5_*.csv")):
        for row in table(path.name):
            collect(dict(row))

    allowed = {"0", "1", "5", "95", "2025", "2026"}  # names of levels, years and scales
    # The pattern below reads a number without its minus sign.
    for value in map(abs, values):
        if value == int(value):
            allowed.add(str(int(value)))
        allowed.update({decimal(value, 1), decimal(value, 3)})
        allowed.update({decimal(100 * value), f"{100 * value:.0f}"})
    text = re.sub(r"`[^`]*`", "", notes())
    written = re.findall(r"(?<![\w,])\d+(?:,\d+)?", text)

    assert [number for number in written if number not in allowed] == []


def test_the_notes_keep_to_association_and_length():
    text = notes().lower()

    for word in ("làm tăng", "giúp", "nhờ"):
        assert not re.search(rf"\b{word}\b", text), word
    assert len([w for w in text.split() if re.search(r"\w", w)]) <= 1100
