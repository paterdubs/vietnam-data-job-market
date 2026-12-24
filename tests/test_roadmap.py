import csv
import json
import time

import numpy as np
import pandas as pd
import pytest

from vnjobs import config, roadmap

CATALOG = pd.DataFrame(
    {
        "skill": ["AI", "Excel", "Power BI", "Python", "SQL", "Tableau", "R"],
        "is_generic": [True, False, False, False, False, False, False],
    }
)


def table(*groups: tuple[int, list[str]], role="Data Analyst", entry=False) -> pd.DataFrame:
    """``(copies, skills)`` groups as a postings table."""
    lists = [list(skills) for copies, skills in groups for _ in range(copies)]
    return pd.DataFrame(
        {"role": [role] * len(lists), "is_entry_level": [entry] * len(lists), "skills": lists}
    )


def steps(result: roadmap.Roadmap) -> list[tuple]:
    return [(s.skill, s.new_matches, s.matches_after, s.mentions, s.basis) for s in result.steps]


def test_path_worked_by_hand():
    # A: 20 x {Excel, SQL, Power BI}; B: 10 x {SQL, Python, Tableau}. Three skills, so 2 needed.
    postings = table((20, ["Excel", "SQL", "Power BI"]), (10, ["SQL", "Python", "Tableau"]))

    result = roadmap.recommend(postings, CATALOG, [])

    assert (result.status, result.n_postings, result.n_matched) == ("ok", 30, 0)
    # Step 1: nothing fits with one skill. Progress: SQL 30/2 = 15, Excel 10, Python 5.
    # Step 2 (has SQL): Excel and Power BI open the 20 A postings, progress 20 each, mentions
    #   20 each, so the name decides.
    # Step 3: A all fits; Python and Tableau open the 10 B postings; Python comes first.
    assert steps(result) == [
        ("SQL", 0, 0, 30, "progress"),
        ("Excel", 20, 20, 20, "new_matches"),
        ("Python", 10, 30, 10, "new_matches"),
    ]


def test_new_matches_outrank_progress():
    # Holding Excel: SQL opens the 4 postings of the first group. Python opens none but has
    # progress 26/2 = 13, far more than SQL's 4. SQL and Tableau tie on everything but the name.
    postings = table((4, ["Excel", "SQL", "Tableau"]), (26, ["Python", "R", "Power BI"]))

    first = roadmap.recommend(postings, CATALOG, ["Excel"]).steps[0]

    assert (first.skill, first.new_matches, first.basis) == ("SQL", 4, "new_matches")


def rare_opening(openings: int) -> pd.DataFrame:
    """40 postings; with Excel held, R or Tableau open ``openings`` of them, the rest none."""
    return table(
        (openings, ["Excel", "R", "Tableau"]), (40 - openings, ["Power BI", "Python", "SQL"])
    )


def test_openings_decide_from_five_percent_on():
    # 2 of 40 is exactly 5%. R and Tableau tie on everything but the name.
    first = roadmap.recommend(rare_opening(2), CATALOG, ["Excel"]).steps[0]

    assert (first.skill, first.new_matches, first.basis) == ("R", 2, "new_matches")


def test_a_single_posting_does_not_decide_a_step():
    # 1 of 40 is 2.5%. Progress: R 1, Power BI 39/2 = 19.5 (tied with Python and SQL; name).
    first = roadmap.recommend(rare_opening(1), CATALOG, ["Excel"]).steps[0]

    assert (first.skill, first.new_matches, first.basis) == ("Power BI", 0, "progress")


def test_a_level_of_zero_lets_one_posting_decide():
    first = roadmap.recommend(rare_opening(1), CATALOG, ["Excel"], min_gain_share=0).steps[0]

    assert (first.skill, first.new_matches, first.basis) == ("R", 1, "new_matches")


def test_below_the_level_openings_are_ignored_but_still_counted():
    # 40 postings, Excel held: Power BI and SQL each open the last one (2.5%). Progress: Power BI
    # 39/2 + 1 = 20.5, SQL 1. Power BI is chosen for its progress and still opens that posting.
    postings = table((39, ["Power BI", "Python", "Tableau"]), (1, ["Excel", "Power BI", "SQL"]))
    first = roadmap.recommend(postings, CATALOG, ["Excel"]).steps[0]

    assert (first.skill, first.new_matches, first.matches_after, first.basis) == (
        "Power BI",
        1,
        1,
        "progress",
    )


def test_the_level_is_a_share_of_the_resampled_weight():
    # Two distinct postings drawn 2 and 38 times: 5% of 40. Drawn 1 and 39 times: 2.5%.
    problem = roadmap.build_problem(
        table((1, ["Excel", "R", "Tableau"]), (1, ["Power BI", "Python", "SQL"])), CATALOG
    )
    required = roadmap.required_counts(problem.matrix.sum(axis=1), 0.6)
    have = roadmap.held_mask(problem, CATALOG, ["Excel"])

    at = roadmap.greedy_path(problem, have, required, weights=np.array([2.0, 38.0]))[0]
    below = roadmap.greedy_path(problem, have, required, weights=np.array([1.0, 39.0]))[0]

    assert (at.skill, at.basis) == ("R", "new_matches")
    assert (below.skill, below.basis) == ("Power BI", "progress")


def test_exactly_sixty_percent_fits():
    five = ["Excel", "Power BI", "Python", "SQL", "Tableau"]
    postings = table((30, five))

    assert roadmap.recommend(postings, CATALOG, five[:3]).n_matched == 30  # 3/5 = 60%
    assert roadmap.recommend(postings, CATALOG, five[:2]).n_matched == 0  # 2/5 = 40%


def test_float_error_does_not_raise_the_requirement():
    # 0.7 * 10 == 7.000000000000001; 0.6 * 5 == 3.0; a plain ceil would ask for 8.
    assert roadmap.required_counts(np.array([10]), 0.7).tolist() == [7]
    assert roadmap.required_counts(np.array([3, 4, 5]), 0.6).tolist() == [2, 3, 3]
    assert roadmap.required_counts(np.array([3, 4, 5]), 0.5).tolist() == [2, 2, 3]


def test_only_postings_with_three_skills_are_considered():
    postings = table((30, ["Excel", "SQL", "R"]), (5, ["Excel", "SQL"]), (5, []))

    assert roadmap.recommend(postings, CATALOG, []).n_postings == 30
    assert roadmap.recommend(postings, CATALOG, [], min_skills=2).n_postings == 35


def test_generic_skills_are_left_out_of_the_share():
    # Without AI: 2 of 3 fits. With AI counted the posting mentions 4 and needs 3.
    postings = table((30, ["AI", "Excel", "SQL", "R"]))

    assert roadmap.recommend(postings, CATALOG, ["Excel", "SQL"]).n_matched == 30
    counted = roadmap.recommend(postings, CATALOG, ["Excel", "SQL"], count_generic=True)
    assert counted.n_matched == 0
    assert [s.skill for s in counted.steps] == ["R"]  # AI is never suggested
    assert roadmap.recommend(postings, CATALOG, ["AI", "Excel", "SQL"]).n_matched == 30


def test_repeated_skill_counts_once():
    postings = table((30, ["Excel", "Excel", "SQL"]))

    assert roadmap.recommend(postings, CATALOG, []).n_postings == 0


def test_too_few_postings_gives_no_suggestion():
    result = roadmap.recommend(table((29, ["Excel", "SQL", "R"])), CATALOG, [])

    assert result == roadmap.Roadmap("too_few_postings", 29, None, ())


def test_empty_table():
    empty = pd.DataFrame({"role": [], "is_entry_level": [], "skills": []})

    assert roadmap.recommend(empty, CATALOG, []).status == "too_few_postings"


def test_user_with_nearly_everything():
    postings = table((30, ["Excel", "SQL", "R"]), (1, ["Python", "Tableau", "Power BI"]))

    one_left = roadmap.recommend(postings, CATALOG, ["Excel", "SQL", "R", "Python"])
    assert one_left.n_matched == 30
    # One posting of 31 is under 5%: the step is chosen by progress and still opens it.
    assert steps(one_left) == [("Power BI", 1, 31, 1, "progress")]

    everything = [s for s in CATALOG.skill]
    done = roadmap.recommend(postings, CATALOG, everything)
    assert (done.status, done.n_matched, done.steps) == ("nothing_to_add", 31, ())


def test_role_and_entry_filters():
    postings = pd.concat(
        [
            table((30, ["Excel", "SQL", "R"]), entry=True),
            table((40, ["Python", "SQL", "R"]), role="Data Engineer"),
        ],
        ignore_index=True,
    )

    assert roadmap.recommend(postings, CATALOG, []).n_postings == 70
    assert roadmap.recommend(postings, CATALOG, [], "Data Engineer").n_postings == 40
    assert roadmap.recommend(postings, CATALOG, [], entry_only=True).n_postings == 30


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"held": ["Cobol"]}, "not in the catalog"),
        ({"role": "Tester"}, "unknown role"),
        ({"threshold": 0}, "threshold"),
        ({"min_skills": 0}, "min_skills"),
        ({"min_gain_share": 1.5}, "min_gain_share"),
    ],
)
def test_bad_arguments_are_rejected(arguments, message):
    postings = table((30, ["Excel", "SQL", "R"]))

    with pytest.raises(ValueError, match=message):
        roadmap.recommend(postings, CATALOG, **{"held": [], **arguments})


def test_bad_tables_are_rejected():
    with pytest.raises(ValueError, match="not in the catalog"):
        roadmap.recommend(table((1, ["Cobol"])), CATALOG, [])
    with pytest.raises(ValueError, match="lacks columns: skills"):
        roadmap.recommend(table((1, [])).drop(columns="skills"), CATALOG, [])
    with pytest.raises(TypeError, match="not one string"):
        roadmap.recommend(table((1, [])), CATALOG, "SQL")


def test_weights_count_a_posting_several_times():
    problem = roadmap.build_problem(table((1, ["Excel", "SQL", "R"])), CATALOG)
    required = roadmap.required_counts(problem.matrix.sum(axis=1), 0.6)
    have = roadmap.held_mask(problem, CATALOG, ["SQL"])

    (first, *_) = roadmap.greedy_path(problem, have, required, weights=np.array([3.0]))

    assert (first.skill, first.new_matches, first.mentions) == ("Excel", 3, 3)


def test_fast_enough_on_data_of_the_real_size():
    rng = np.random.default_rng(1)
    names = [f"skill{i:03d}" for i in range(130)]
    catalog = pd.DataFrame({"skill": names, "is_generic": False})
    postings = pd.DataFrame(
        {
            "role": "Data Analyst",
            "is_entry_level": False,
            "skills": [list(rng.choice(names, 8, replace=False)) for _ in range(1500)],
        }
    )

    start = time.perf_counter()
    result = roadmap.recommend(postings, catalog, names[:5])

    # The target is 0.3 s; the looser bound keeps a busy machine from failing the test.
    assert time.perf_counter() - start < 1.5
    assert len(result.steps) == 3


# The written notes against the saved results.


def _read(name: str) -> str:
    return (config.RESULTS_DIR / name).read_text(encoding="utf-8")


def _percent(share: float) -> str:
    return f"{share * 100:.1f}%".replace(".", ",")


def _thousands(number: int) -> str:
    return f"{number:,}".replace(",", ".")


def test_notes_quote_the_saved_results():
    notes = _read("roadmap_notes.md")
    summary = json.loads(_read("roadmap_summary.json"))
    rows = list(csv.DictReader(_read("roadmap_sensitivity.csv").splitlines()))
    baseline = list(csv.DictReader(_read("roadmap_baseline.csv").splitlines()))

    def cell(role, profile, scenario="base"):
        (found,) = [
            r for r in rows if (r["role"], r["profile"], r["scenario"]) == (role, profile, scenario)
        ]
        return found

    def base(role, profile):
        (found,) = [r for r in baseline if (r["role"], r["profile"]) == (role, profile)]
        return found

    counts, by_role = summary["counts"], summary["by_role"]
    scenario, compared = summary["scenarios"], summary["baseline"]
    analyst = by_role["Data Analyst"]
    considered = counts["Data Analyst"]["considered"]
    horizons = {
        (r["role"], r["steps"], r["rule"]): int(r["matches"])
        for r in csv.DictReader(_read("roadmap_horizons.csv").splitlines())
    }
    old_total = sum(
        int(r["matches_after_3"].split(".")[0]) for r in rows if r["scenario"] == "min_gain_0"
    )

    def same(name, key="same_first"):
        return f"{scenario[name][key]}/{scenario[name]['cases']}"

    def lowest(role):
        return _percent(by_role[role]["bootstrap_first_min"])

    table = [
        "| "
        + " | ".join(
            [role]
            + [
                _thousands(horizons[role, steps, rule])
                for steps in ("3", "6")
                for rule in ("5%", "0%", "popular")
            ]
        )
        + " |"
        for role in by_role
    ]
    expected = table + [
        f"từ {considered} thành {cell('Data Analyst', 'none', 'count_generic')['n_postings']}",
        f"giữ nguyên ở {same('count_generic')} trường hợp",
        f"BI có {counts['BI']['considered']} tin",
        f"Database Administrator có {counts['Database Administrator']['considered']} tin",
        f"Data Engineer được {horizons['Data Engineer', '6', '3%']} "
        f"(5%: {horizons['Data Engineer', '6', '5%']})",
        f"Data Scientist chỉ {horizons['Data Scientist', '6', '3%']} "
        f"(5%: {horizons['Data Scientist', '6', '5%']})",
        f"{considered} tin xét được trên {counts['Data Analyst']['postings']}",
        f"từ {lowest('Data Analyst')} đến {_percent(analyst['bootstrap_first_max'])}",
        f"{analyst['same_first']}/{analyst['cases']} trường hợp độ nhạy",
        f"Data Engineer (thấp nhất {lowest('Data Engineer')})",
        f"AI/ML Engineer (thấp nhất {lowest('AI/ML Engineer')})",
        f"chỉ giữ nguyên {lowest('Data Scientist')}",
        f"50% giữ nguyên bộ ba ở {same('threshold_50', 'same_set')} trường hợp",
        f"70% ở {same('threshold_70', 'same_set')}",
        f"0% chỉ giữ {same('min_gain_0', 'same_set')}; sang 3% giữ "
        f"{same('min_gain_3', 'same_set')}, sang 10% giữ {same('min_gain_10', 'same_set')}",
        f"xét được còn {cell('Data Analyst', 'none', 'drop_C')['n_postings']}",
        f"ở {same('drop_C')} trường hợp còn đủ tin",
        f"chỉ lấy 2026: {same('only_2026')}",
        f"{same('min_skills_2')} và {same('min_skills_4')}",
        f"đầu tiên {compared['same_first']} lần, cùng bộ ba {compared['same_set']} lần",
        f"ở {compared['roadmap_more']} trường hợp, bằng ở {compared['equal']}, "
        f"kém ở {compared['popular_more']}",
        f"đạt {_thousands(compared['matches_roadmap'])} lượt tin phù hợp; luật cũ đạt "
        f"{_thousands(old_total)}; thử mọi bộ ba đạt "
        f"{_thousands(compared['matches_best_triple'])}",
        f"({base('Tất cả Data/AI', 'none')['matches_roadmap']} so với "
        f"{base('Tất cả Data/AI', 'none')['matches_best_triple']} tin)",
    ]
    assert [text for text in expected if text not in notes] == []

    test_set = {
        v["metric"]: v["value"]
        for v in json.loads(_read("eval_test.json"))["verdicts"]
        if v["task"] == "skills"
    }
    for metric in ("precision", "recall"):
        assert f"{metric} {test_set[metric]:.3f}".replace(".", ",") in notes


def test_notes_statements_about_the_first_skill():
    rows = list(csv.DictReader(_read("roadmap_sensitivity.csv").splitlines()))
    analyst = [r for r in rows if r["role"] == "Data Analyst"]

    assert {r["skill_1"] for r in analyst if r["profile"] == "none"} == {"SQL"}
    others = {r["scenario"] for r in analyst if r["profile"] == "excel_sql"
              and r["skill_1"] != "Power BI"}  # fmt: skip
    assert others == {"drop_C"}


def test_notes_statements_about_the_levels():
    rows = list(csv.DictReader(_read("roadmap_horizons.csv").splitlines()))
    total = {(r["role"], r["steps"], r["rule"]): int(r["matches"]) for r in rows}
    cells = {(role, steps) for role, steps, _ in total}

    assert all(total[role, "3", "3%"] >= total[role, "3", "5%"] for role, _ in cells)
    assert all(total[*cell, "10%"] <= total[*cell, "5%"] for cell in cells)
    for role in ("Data Engineer", "Data Scientist"):
        (row,) = [r for r in rows if (r["role"], r["steps"], r["rule"]) == (role, "3", "5%")]
        assert row["equal_popular"] == row["profiles"]
