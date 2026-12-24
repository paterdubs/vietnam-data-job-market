"""Hand-made examples for the Data/AI analyses, and the notes checked against the saved files.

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

from analysis import c_common as cc  # noqa: E402
from analysis import c_entry as entry  # noqa: E402
from analysis import c_pairs as pairs  # noqa: E402
from analysis import c_salary as salary  # noqa: E402
from analysis import c_skills as skills_by_role  # noqa: E402
from analysis import c_structure as structure  # noqa: E402

NOTES = config.RESULTS_DIR / "notes_data_jobs.md"
ALL = cc.ALL


# --- Hand-made examples -------------------------------------------------------


def postings(roles: list[str], **columns) -> pd.DataFrame:
    n = len(roles)
    frame = pd.DataFrame(
        {
            "id": range(n),
            "year": 2025,
            "source_group": "A",
            "role": roles,
            "company_key": [f"c{i}" for i in range(n)],
            "title_group": [f"t{i}" for i in range(n)],
            "has_requirements": True,
            "is_entry_level": False,
        }
    )
    return cc.prepare(frame.assign(**columns))


def skill_table(**members: range) -> pd.DataFrame:
    rows = [(i, name) for name, ids in members.items() for i in ids]
    return pd.DataFrame(rows, columns=["id", "skill"])


def test_both_intervals_are_wider_apart_when_one_company_posts_everything_alike():
    frame = postings(["BI"] * 80, company_key=["big"] * 40 + [f"c{i}" for i in range(40)])
    flags = np.array([[1.0]] * 40 + [[0.0]] * 40)

    [row] = cc.shares_of_flags(frame, flags, cc.resamples(frame))

    assert (row["count"], row["n"], row["share"]) == (40, 80, 0.5)
    assert row["company_high"] - row["company_low"] > row["wilson_high"] - row["wilson_low"]


def test_a_skill_mentioned_fewer_than_30_times_gives_no_direction():
    assert cc.verdict(0.1, 0.2, smallest_n=100, mentions=29) == "không đủ tin"
    assert cc.verdict(0.1, 0.2, smallest_n=100, mentions=30) == "tăng"
    assert cc.verdict(-0.1, 0.2, smallest_n=100, mentions=30) == "chưa đủ bằng chứng"


def test_only_roles_with_30_postings_get_their_own_group():
    frame = postings(["BI"] * 29 + ["Data Analyst"] * 31)

    assert [name for name, _ in cc.groups_of(frame)] == [ALL, "Data Analyst"]


def test_small_items_are_pooled_and_the_total_is_kept():
    matrix = np.array([[1.0, 0, 0]] * 40 + [[0, 1.0, 0]] * 5 + [[0, 0, 1.0]] * 4)

    names, pooled = structure.pooled(["a", "b", "c"], matrix)

    assert names == ["a", cc.POOLED]
    assert pooled.sum(axis=0).tolist() == [40, 9]


def test_city_names_without_diacritics_are_removed_only_from_accented_addresses():
    pattern = structure.city_tag_pattern()
    tagged = "Ha Noi Tầng 2, phố Huế, Hà Nội Ha Noi"

    assert "Ha Noi" not in structure.without_city_tags(tagged, pattern)
    assert "Hà Nội" in structure.without_city_tags(tagged, pattern)
    assert structure.without_city_tags("Ha Noi", pattern) == "Ha Noi"
    assert "Ha Noi Highway" in structure.without_city_tags("Đường Ha Noi Highway", pattern)


def test_generic_skills_are_not_ranked_with_the_specific_ones():
    table = pd.DataFrame(
        {"skill": ["AI", "SQL", "R"], "share": [0.9, 0.5, 0.7], "is_generic": [True, False, False]}
    )

    assert skills_by_role.ranks(table) == [None, 2, 1]


def test_skills_that_share_postings_only_through_the_role_have_a_role_lift_of_one():
    # Two skills that every posting of one role lists and no posting of the other does.
    frame = postings(["AI/ML Engineer"] * 50 + ["Data Analyst"] * 50)
    skills = skill_table(PyTorch=range(50), LLM=range(50))

    [row] = pairs.pair_rows(frame, skills, ["LLM", "PyTorch"], cc.resamples(frame), by_role=True)

    assert row["shared"] == 50
    assert row["lift"] == pytest.approx(2.0)
    assert row["role_lift"] == pytest.approx(1.0)
    assert row["verdict"] == pairs.BY_ROLE_ONLY


def test_pairs_under_30_shared_postings_are_left_out():
    frame = postings(["BI"] * 100)
    skills = skill_table(SQL=range(29), R=range(29))

    assert pairs.pair_rows(frame, skills, ["R", "SQL"], cc.resamples(frame), False) == []


@pytest.mark.parametrize(
    ("bounds", "expected"),
    [
        ((1.2, 1.5, 1.1, 1.4), pairs.TOGETHER),
        ((1.2, 1.5, 0.9, 1.1), pairs.BY_ROLE_ONLY),
        ((1.2, 1.5, 0.5, 0.9), pairs.APART),
        ((0.9, 1.5, 1.1, 1.4), pairs.UNSURE),
        ((0.5, 0.9, 1.1, 1.4), pairs.SELDOM),
    ],
)
def test_the_pooled_lift_is_read_before_the_role_lift(bounds, expected):
    assert pairs.verdict(*bounds) == expected


def test_salary_cells_under_30_postings_are_not_reported():
    frame = postings(
        ["Data Analyst"] * 30 + ["BI"] * 29,
        experience_band="1 năm",
        has_comparable_salary=True,
        monthly_salary_million_vnd=[10.0] * 30 + [50.0] * 29,
    )

    rows = salary.cell_rows(frame)
    roles = {r["role"] for r in rows if r["scenario"] == "all" and r["breakdown"] == "role"}

    assert roles == {"Data Analyst"}
    assert min(r["n"] for r in rows) >= 30


def test_a_posting_with_two_signs_counts_in_neither_only_column():
    frame = pd.DataFrame(
        {
            "entry_from_experience": [True, True],
            "entry_from_title": [True, False],
            "entry_from_job_type": [False, False],
            "entry_from_text": [None, None],
        }
    )

    labels, flags = entry.component_flags(frame)
    totals = dict(zip(labels, flags.sum(axis=0), strict=True))

    assert totals["experience_field", "any"] == 2
    assert totals["experience_field", "only"] == 1
    assert totals["title", "only"] == 0


def test_the_one_year_table_counts_only_one_year_postings_whose_text_was_read():
    frame = postings(
        ["Data Analyst"] * 40 + ["BI"] * 35,
        experience_band=["1 năm"] * 31 + ["2 năm"] * 9 + ["1 năm"] * 29 + ["2 năm"] * 6,
        is_entry_level=[True] * 5 + [False] * 26 + [True] * 9 + [False] * 35,
        # The last Data Analyst one-year posting is a range: its text is never read.
        entry_from_text=[False] * 30 + [None] + [False] * 44,
    )

    rows = entry.one_year_rows(frame, cc.resamples(frame))
    found = {r["group"]: (r["count"], r["n"]) for r in rows if r["scenario"] == "all"}

    # BI has 29 such postings: too few for a row of its own, but still part of the total.
    assert found == {ALL: (5, 59), "Data Analyst": (5, 30)}


def test_the_source_comparison_counts_each_source_scope_and_way_of_counting():
    frame = pd.DataFrame(
        {
            "id": range(120),
            "company_key": [f"c{i}" for i in range(120)],
            "source_group": ["A"] * 80 + ["C"] * 40,
            "is_data_ai": [True] * 30 + [False] * 50 + [True] * 29 + [False] * 11,
            "entry_from_text": [True] * 15 + [False] * 65 + [True] * 4 + [False] * 36,
            "is_entry_level": [True] * 20 + [False] * 60 + [True] * 6 + [False] * 34,
        }
    )

    rows = entry.one_year_source_rows(frame)
    found = {(r["scope"], r["source_group"], r["counting"]): (r["count"], r["n"]) for r in rows}

    # Data/AI of source C has 29 postings, so it gets no row of its own.
    assert found == {
        ("all", "A", "text"): (15, 80),
        ("all", "A", "all_signals"): (20, 80),
        ("data_ai", "A", "text"): (15, 30),
        ("data_ai", "A", "all_signals"): (20, 30),
        ("all", "C", "text"): (4, 40),
        ("all", "C", "all_signals"): (6, 40),
    }


def test_the_saved_source_comparison_agrees_with_the_whole_market_analysis():
    by_source = one("b_b3_entry_by_source.csv", source_group="A")
    ours = one("c_entry_one_year_by_source.csv", scope="all", source_group="A", counting="text")

    assert (ours["n"], ours["share"]) == (by_source["n_one_year"], by_source["one_year_open_share"])
    assert float(ours["count"]) == float(by_source["one_year_open"])


# --- The notes against the saved results --------------------------------------


@lru_cache
def rows_of(name: str) -> tuple[dict, ...]:
    with (config.RESULTS_DIR / name).open(encoding="utf-8", newline="") as handle:
        return tuple(csv.DictReader(handle))


def one(name: str, **where: str) -> dict:
    found = [r for r in rows_of(name) if all(r[k] == v for k, v in where.items())]
    assert len(found) == 1, (name, where, len(found))
    return found[0]


def vn(value: str | float, digits: int = 1) -> str:
    return f"{float(value):,.{digits}f}".translate(str.maketrans(",.", ".,"))


def pc(value: str | float) -> str:
    return vn(float(value) * 100) + "%"


def span(low: str, high: str) -> str:
    return f"{pc(low)[:-1]}–{pc(high)}"


def section(heading: str) -> list[str]:
    """Lines from a heading to the next heading."""
    lines = NOTES.read_text(encoding="utf-8").splitlines()
    start = next(i for i, x in enumerate(lines) if x.startswith("#") and heading in x)
    rest = lines[start + 1 :]
    end = next((i for i, x in enumerate(rest) if x.startswith("#")), len(rest))
    return rest[:end]


def table_rows(lines: list[str]) -> list[list[str]]:
    """Body rows of every table in the lines."""
    rows = []
    for i, line in enumerate(lines):
        if not line.startswith("|") or line.startswith("|---"):
            continue
        if i + 1 < len(lines) and lines[i + 1].startswith("|---"):
            continue
        rows.append([cell.strip() for cell in line.strip("|").split("|")])
    assert rows, "no table found"
    return rows


def share_cells(row: dict) -> list[str]:
    return [
        vn(row["count"], 0),
        pc(row["share"]),
        span(row["wilson_low"], row["wilson_high"]),
        span(row["company_low"], row["company_high"]),
    ]


def test_the_composition_tables_show_the_saved_shares():
    for heading, dimensions in (
        ("### Vị trí", ["role"]),
        ("### Cấp bậc", ["job_level", "experience_band", "industry_group"]),
    ):
        saved = [
            r
            for d in dimensions
            for r in rows_of("c_structure_shares.csv")
            if (r["scenario"], r["group"], r["dimension"]) == ("all", ALL, d)
        ]

        assert table_rows(section(heading)) == [[r["item"], *share_cells(r)] for r in saved]


def test_the_place_table_shows_each_scenario():
    labels = {
        "Mọi tin": "all",
        "Bỏ nhóm A": "drop_A",
        "Bỏ nhóm B": "drop_B",
        "Bỏ nhóm C": "drop_C",
        "Chỉ 2025": "only_2025",
        "Chỉ 2026": "only_2026",
    }
    for label, n, *cells in table_rows(section("### Địa điểm")):
        for province, cell in zip(("Hà Nội", "TP. Hồ Chí Minh"), cells, strict=True):
            row = one(
                "c_structure_shares.csv",
                scenario=labels[label],
                group=ALL,
                dimension="province",
                item=province,
            )
            assert n == vn(row["n"], 0)
            assert cell == f"{pc(row['share'])} ({span(row['company_low'], row['company_high'])})"


@pytest.mark.parametrize(
    "role", [ALL, "Data Analyst", "AI/ML Engineer", "Data Engineer", "Data Scientist"]
)
def test_each_skill_table_lists_the_top_of_its_role(role):
    lines = section(f"### {role} (n = ")
    shown = table_rows(lines)

    for rank, cells in enumerate(shown, start=1):
        row = one("c_skills_by_role.csv", scenario="all", group=role, rank=str(rank))
        assert cells == [row["skill"], *share_cells(row)]


def test_the_generic_skills_table_matches():
    for role, n, *cells in table_rows(section("### Hai kỹ năng chung chung")):
        for skill, cell in zip(("AI", "NoSQL"), cells, strict=True):
            row = one("c_skills_by_role.csv", scenario="all", group=role, skill=skill)
            assert n == vn(row["n"], 0)
            assert cell == f"{pc(row['share'])} ({span(row['company_low'], row['company_high'])})"


def test_the_contrast_table_matches_and_holds_wherever_there_are_enough_postings():
    for comparison, skill, share_a, share_b, gap, bounds in table_rows(
        section("### So sánh Data Analyst")
    ):
        role_a, role_b = comparison.split(" − ")
        where = {"role_a": role_a, "role_b": role_b, "skill": skill}
        row = one("c_skills_contrast.csv", scenario="all", **where)

        assert [share_a, share_b] == [pc(row["share_a"]), pc(row["share_b"])]
        assert gap == vn(float(row["difference"]) * 100)
        low, high = (vn(float(row[k]) * 100) for k in ("ci_low", "ci_high"))
        assert bounds == f"{low} đến {high}"
        verdicts = {
            r["verdict"]
            for r in rows_of("c_skills_contrast.csv")
            if all(r[k] == v for k, v in where.items())
        }
        assert verdicts - {"không đủ tin"} == {row["verdict"]}, where


def test_the_pair_table_shows_both_lifts():
    for pair, shared, lift, role_lift, verdict in table_rows(section("## C3.")):
        a, b = pair.split(" – ")
        row = one("c_pairs_all.csv", scenario="all", skill_a=a, skill_b=b)

        assert (shared, verdict) == (row["shared"], row["verdict"])
        for text, keys in (
            (lift, ("lift", "ci_low", "ci_high")),
            (role_lift, ("role_lift", "role_ci_low", "role_ci_high")),
        ):
            point, low, high = (vn(row[k], 2) for k in keys)
            assert text == f"{point} ({low}–{high})"


def test_the_pairs_inside_a_role_match():
    for role, pair, shared, n, lift, bounds in table_rows(section("### Trong riêng từng vị trí")):
        a, b = pair.split(" – ")
        row = one("c_pairs_by_role.csv", scenario="all", role=role, skill_a=a, skill_b=b)

        assert (shared, n, lift) == (row["shared"], row["n"], vn(row["lift"], 2))
        assert bounds == f"{vn(row['ci_low'], 2)}–{vn(row['ci_high'], 2)}"
        assert float(row["ci_low"]) > 1


def salary_cells(row: dict) -> list[str]:
    return [
        row["n"],
        vn(row["p25"]),
        vn(row["median"]),
        vn(row["p75"]),
        f"{vn(row['ci_low'])}–{vn(row['ci_high'])}",
    ]


def salary_cell(breakdown: str, role: str = "", band: str = "") -> dict:
    return one(
        "c_salary_cells.csv",
        scenario="all",
        breakdown=breakdown,
        role=role,
        experience_band=band,
        source_group="",
    )


def test_the_salary_tables_match():
    for label, *cells in table_rows(section("## C4.")):
        row = salary_cell("all") if label == "Mọi tin Data/AI" else salary_cell("role", label)
        assert cells == salary_cells(row)

    crossed = table_rows(section("### Vị trí × kinh nghiệm"))
    for label, *cells in crossed:
        role, band = label.split(", ", 1)
        assert cells == salary_cells(salary_cell("role_experience", role, band))
    saved = [
        r
        for r in rows_of("c_salary_cells.csv")
        if (r["scenario"], r["breakdown"]) == ("all", "role_experience")
    ]
    assert len(crossed) == len(saved)

    labels = {
        "Mọi tin người mới": ("entry_level", ""),
        "Data Analyst, người mới": ("role_entry_level", "Data Analyst"),
        "AI/ML Engineer, người mới": ("role_entry_level", "AI/ML Engineer"),
    }
    for label, *cells in table_rows(section("### Lương của tin người mới")):
        assert cells == salary_cells(salary_cell(*labels[label]))


def test_the_disclosure_table_matches():
    for label, n, count, share, bounds in table_rows(section("### Ai có ghi lương")):
        if label == "Mọi tin Data/AI":
            where = {"breakdown": "all"}
        elif label.startswith("Nhóm nguồn "):
            where = {"breakdown": "source_group", "source_group": label[-1]}
        else:
            where = {"breakdown": "role", "role": label}
        row = one("c_salary_disclosure.csv", scenario="all", **where)

        assert [n, count, share] == [vn(row["n"], 0), vn(row["count"], 0), pc(row["share"])]
        assert bounds == span(row["company_low"], row["company_high"])


def test_the_newcomer_tables_match():
    names = {
        "Ô kinh nghiệm": "experience_field",
        "Tiêu đề": "title",
        "Hình thức": "job_type",
        "Nội dung": "text",
    }
    for label, count, share, bounds, only in table_rows(section("### Vì sao một tin")):
        component = next(v for k, v in names.items() if label.startswith(k))
        where = {"scenario": "all", "component": component}
        any_row = one("c_entry_components.csv", kind="any", **where)
        only_row = one("c_entry_components.csv", kind="only", **where)

        assert [count, share] == [vn(any_row["count"], 0), pc(any_row["share"])]
        assert bounds == span(any_row["wilson_low"], any_row["wilson_high"])
        assert only == vn(only_row["count"], 0)

    for role, n, count, share, bounds in table_rows(section("### Tỷ lệ theo vị trí")):
        row = one("c_entry_by_role.csv", scenario="all", group=role)

        assert [n, count, share] == [vn(row["n"], 0), vn(row["count"], 0), pc(row["share"])]
        assert bounds == span(row["company_low"], row["company_high"])


def test_the_newcomer_skill_tables_match_their_group():
    lines = section("### Kỹ năng: tin người mới")
    group = None
    seen = set()
    for i, line in enumerate(lines):
        heading = re.match(r"\*\*(.+?)\*\* \(tin người mới n = (\d+), mọi tin n = (\d+)\)", line)
        if heading:
            group, sizes = heading[1], (heading[2], heading[3])
            seen.add(group)
        elif group and line.startswith("|") and not line.startswith(("|---", "| Kỹ năng")):
            skill, new, every, gap, bounds, verdict = [
                c.strip() for c in lines[i].strip("|").split("|")
            ]
            row = one("c_entry_skills.csv", scenario="all", group=group, skill=skill)

            assert (row["n_entry"], row["n_all"]) == sizes
            assert [new, every] == [pc(row["share_entry"]), pc(row["share_all"])]
            assert gap == vn(float(row["difference"]) * 100)
            low, high = (vn(float(row[k]) * 100) for k in ("ci_low", "ci_high"))
            assert (bounds, verdict) == (f"{low} đến {high}", row["verdict"])
    assert seen == {ALL, "Data Analyst", "AI/ML Engineer"}


def test_the_headline_findings_quote_the_right_rows():
    def share(group, skill):
        row = one("c_skills_by_role.csv", scenario="all", group=group, skill=skill)
        return pc(row["share"])

    first = " ".join(section("### 1. "))
    assert all(f"{s} {share('Data Analyst', s)}" in first for s in ("Power BI", "Excel"))
    assert f"SQL xuất hiện ở {share('Data Analyst', 'SQL')}" in first

    second = " ".join(section("### 2. "))
    for skill in ("Excel", "Power BI", "Machine Learning", "PyTorch", "ETL", "Spark", "Python"):
        roles = ("Data Analyst", "AI/ML Engineer", "Data Engineer")
        assert f"{skill} " + " / ".join(share(r, skill) for r in roles) in second

    third = " ".join(section("### 3. "))
    row = one("c_entry_by_role.csv", scenario="all", group="Data Analyst")
    assert f"{vn(row['count'], 0)}/{row['n']} tin" in third and pc(row["share"]) in third

    fourth = " ".join(section("### 4. "))
    for b in ("SQL", "Tableau"):
        row = one(
            "c_pairs_by_role.csv",
            scenario="all",
            role="Data Analyst",
            skill_a="Power BI",
            skill_b=b,
        )
        assert f"Power BI – {b} {vn(row['lift'], 2)}" in fourth

    fifth = " ".join(section("### 5. "))
    assert f"là {vn(salary_cell('role', 'Data Analyst')['median'])} triệu" in fifth
    assert f"là {vn(salary_cell('role_entry_level', 'Data Analyst')['median'])} triệu" in fifth


def test_the_counts_the_notes_take_from_whole_files_are_right():
    text = NOTES.read_text(encoding="utf-8")
    pooled = [r for r in rows_of("c_pairs_all.csv") if r["scenario"] == "all"]
    verdicts = [r["verdict"] for r in pooled]
    assert f"Trong {len(pooled)} cặp đủ tin chung: {verdicts.count(pairs.TOGETHER)} cặp" in text
    for verdict in (pairs.BY_ROLE_ONLY, pairs.UNSURE, pairs.SELDOM):
        assert f"{verdicts.count(verdict)} cặp" in text

    top = [
        r
        for r in rows_of("c_skills_by_role.csv")
        if r["scenario"] == "all" and r["rank"] and float(r["rank"]) <= 10
    ]
    wider = sum(r["wider_interval"] == "company" for r in top)
    assert f"trong {len(top)} dòng" in text and f"ở {wider} dòng" in text

    crossed = [
        r
        for r in rows_of("c_salary_cells.csv")
        if (r["scenario"], r["breakdown"]) == ("all", "role_experience")
    ]
    assert (
        f"Chỉ {len(crossed)} ô đủ 30 tin, thuộc {len({r['role'] for r in crossed})} vị trí" in text
    )


def printable(value, found: set[str]) -> None:
    if isinstance(value, dict):
        for item in value.values():
            printable(item, found)
    elif isinstance(value, list):
        for item in value:
            printable(item, found)
    elif value not in (None, "") and not isinstance(value, bool):
        try:
            number = float(value)
        except ValueError:
            return
        scales = (1, 100) if abs(number) <= 1 else (1,)
        for scale in scales:
            found.update(vn(abs(number) * scale, digits) for digits in (0, 1, 2, 3))


def test_every_number_in_the_notes_comes_from_the_result_files():
    found: set[str] = set()
    for path in sorted(config.RESULTS_DIR.glob("c_*.csv")):
        if not path.name.startswith("c5_"):
            printable(list(rows_of(path.name)), found)
    printable(json.loads((config.RESULTS_DIR / "eval_test.json").read_text("utf-8")), found)
    # Years, confidence level, reporting minimum, the experience bands, the ten largest
    # posters, and counts checked by the test above or quoted from the evaluation report.
    fixed = {"1", "2", "3", "4", "5", "7", "8", "10", "30", "95", "2025", "2026"}
    pooled = [r for r in rows_of("c_pairs_all.csv") if r["scenario"] == "all"]
    counted = [len(pooled)]
    counted += [sum(r["verdict"] == v for r in pooled) for v in {r["verdict"] for r in pooled}]
    fixed |= {str(n) for n in counted} | {"50", "47"}
    text = re.sub(r"`[^`]*`|```.*?```", "", NOTES.read_text(encoding="utf-8"), flags=re.DOTALL)

    printed = set(re.findall(r"(?<![\w.,])\d+(?:\.\d{3})*(?:,\d+)?(?![\w]|[.,]\d)", text))

    assert printed, "the notes hold no figures"
    assert printed - fixed <= found, sorted(printed - fixed - found)
