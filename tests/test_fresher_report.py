"""The report for newcomers must quote the result files exactly and stay within two pages.

Each figure is rebuilt from its own cell, together with the words around it, so that a
number copied from the wrong row fails as well as a mistyped one.
"""

import csv
import json
import re

from vnjobs import config

REPORT = config.PROJECT_ROOT / "reports" / "fresher_data_2026.md"
MIN_WORDS, MAX_WORDS = 700, 900

# Figures that state a definition, a period or a licence and are not measurements.
FIXED_TEXT = [
    'Tin ghi đúng "1 năm"',
    "đòi dưới 1 năm",
    "khoảng tin cậy 95%",
    "ít nhất 60% kỹ năng",
    "từ 3 kỹ năng",
    "năm 2025–2026",
    "thang 0 đến 1",
    "đầu dưới sát 0",
    "CC BY-NC 4.0",
    "fresher_data_2026",
]


def rows(name: str) -> list[dict[str, str]]:
    with (config.RESULTS_DIR / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def row(name: str, **where: str) -> dict[str, str]:
    found = [r for r in rows(name) if all(r[key] == value for key, value in where.items())]
    assert found, f"{name} has no row for {where}"
    # Some files repeat a row word for word; different rows under one key are an error.
    assert all(r == found[0] for r in found), f"{name} is ambiguous for {where}"
    return found[0]


def load(name: str) -> dict:
    return json.loads((config.RESULTS_DIR / name).read_text(encoding="utf-8"))


def dec(value: str | float, digits: int = 1) -> str:
    return f"{float(value):.{digits}f}".replace(".", ",")


def pct(value: str | float) -> str:
    return dec(float(value) * 100) + "%"


def count(value: str | float) -> str:
    return f"{int(float(value)):,}".replace(",", ".")


def span(low: str, high: str) -> str:
    return f"{dec(float(low) * 100)}–{pct(high)}"


def skill(role: str, name: str) -> dict[str, str]:
    return row("c_skills_by_role.csv", scenario="all", group=role, skill=name)


def skill_claims() -> list[str]:
    claims = []
    table = {
        "SQL": "SQL",
        "Power BI": "Power BI",
        "Excel": "Excel",
        "Python": "Python (ngôn ngữ lập trình)",
        "Tableau": "Tableau (giống Power BI)",
    }
    for name, label in table.items():
        cell = skill("Data Analyst", name)
        interval = span(cell["company_low"], cell["company_high"])
        claims.append(f"| {label} | {pct(cell['share'])} | {interval} |")
    claims.append(f"(n = {skill('Data Analyst', 'SQL')['n']} tin có phần yêu cầu)")

    for role, names in {
        "AI/ML Engineer": ["Python", "Machine Learning"],
        "Data Engineer": ["SQL", "Python", "ETL"],
    }.items():
        for name in names:
            cell = skill(role, name)
            label = "ETL (chuyển và làm sạch dữ liệu)" if name == "ETL" else name
            interval = span(cell["company_low"], cell["company_high"])
            claims.append(f"{label} {pct(cell['share'])} (khoảng {interval})")
        claims.append(f"n = {cell['n']}.")
    return claims


def roadmap_claims() -> list[str]:
    start = row("roadmap_baseline.csv", role="Data Analyst", profile="none")
    known = row("roadmap_baseline.csv", role="Data Analyst", profile="excel_sql")
    step = {"role": "Data Analyst", "profile": "excel_sql", "scenario": "base"}
    path = row("roadmap_sensitivity.csv", **step)
    narrow = row("roadmap_sensitivity.csv", **{**step, "scenario": "drop_C"})
    first = row("roadmap_sensitivity.csv", **{**step, "profile": "none"})

    assert first["new_matches_1"] == "0", "the report calls SQL alone a stepping stone"
    for role in ("Data Engineer", "AI/ML Engineer"):
        other = row("roadmap_sensitivity.csv", role=role, profile="none", scenario="base")
        few = int(other["matches_after_3"]) < 0.1 * int(other["n_postings"])
        assert few, f"the report says three skills reach very few {role} postings"
    popular = start["popular"].replace(" > ", ", ")
    return [
        f"ở đây là {start['n_postings']} tin.",
        f"đi lần lượt {start['roadmap'].replace(' > ', ' → ')} thì đáp ứng "
        f"{start['matches_roadmap']} tin",
        f"({popular}) chỉ được {start['matches_popular']} tin",
        f"(trong {known['n_postings']} tin)",
        f"| Excel, SQL | {known['n_matched']} |",
        f"| thêm {path['skill_1']} | {path['matches_after_1']} |",
        f"| thêm {path['skill_2']} | {path['matches_after_2']} |",
        f"| thêm {path['skill_3']} | {path['matches_after_3']} |",
        f"chỉ còn {narrow['n_postings']} tin",
    ]


def newcomer_claims() -> list[str]:
    band = row(
        "c_structure_shares.csv",
        scenario="all",
        group="Data Analyst",
        dimension="experience_band",
        item="Không yêu cầu hoặc dưới 1 năm",
    )
    one_year = {
        group: row("c_entry_one_year.csv", scenario="all", group=group)
        for group in ("Data Analyst", "Tất cả Data/AI")
    }
    every = row("c_entry_by_role.csv", scenario="all", group="Data Analyst")
    narrow = row("c_entry_by_role.csv", scenario="drop_C", group="Data Analyst")

    def interval(found: dict[str, str]) -> str:
        return span(found["company_low"], found["company_high"])

    analyst, everyone = one_year["Data Analyst"], one_year["Tất cả Data/AI"]
    return [
        f'{pct(band["share"])} ghi "không yêu cầu" hoặc "dưới 1 năm" kinh nghiệm '
        f"(khoảng {interval(band)}, n = {band['n']})",
        f"Chỉ {pct(analyst['share'])} tin Data Analyst loại này nhận người mới "
        f"({count(analyst['count'])}/{analyst['n']}, khoảng {interval(analyst)})",
        f"Data/AI: {pct(everyone['share'])} ({count(everyone['count'])}/{everyone['n']}, "
        f"khoảng {interval(everyone)})",
        f"{pct(every['share'])} tin Data Analyst nhận người mới",
        f"còn {pct(narrow['share'])} ({count(narrow['count'])}/{narrow['n']})",
    ]


def entry_and_salary_claims() -> list[str]:
    cell = {"scenario": "all", "role": "Data Analyst", "experience_band": "", "source_group": ""}
    pay = row("c_salary_cells.csv", breakdown="role", **cell)
    new = row("c_salary_cells.csv", breakdown="role_entry_level", **cell)
    disclosed = row(
        "c_salary_disclosure.csv", scenario="all", breakdown="role", role="Data Analyst"
    )

    narrow = row(
        "c_salary_cells.csv",
        breakdown="role",
        **{**cell, "scenario": "drop_C"},
    )

    claims = newcomer_claims() + [
        f"còn {dec(narrow['median'])} triệu (n = {narrow['n']})",
    ]
    for label, found in {"Mọi tin": pay, "Tin cho người mới": new}.items():
        claims.append(
            f"| {label} | {dec(found['median'])} triệu | "
            f"{dec(found['ci_low'])}–{dec(found['ci_high'])} triệu | {found['n']} |"
        )
    claims += [
        f"khoảng {dec(new['p25'])}–{dec(new['p75'])} triệu",
        f"chỉ {pct(disclosed['share'])} tin Data Analyst",
        f"({count(disclosed['count'])}/{disclosed['n']}, khoảng "
        f"{span(disclosed['company_low'], disclosed['company_high'])})",
    ]
    return claims


def market_claims() -> list[str]:
    salary = load("c5_summary.json")
    change = {"start_year": "2022", "end_year": "2025"}
    pooled = row("a_a2_changes.csv", source_group="all", **change)
    same = row("a_a2_changes.csv", source_group="A", **change)
    place = {"scenario": "all", "group": "Tất cả Data/AI", "dimension": "province"}
    hanoi = row("c_structure_shares.csv", item="Hà Nội", **place)
    hcm = row("c_structure_shares.csv", item="TP. Hồ Chí Minh", **place)

    assert salary["significant_after_adjustment"] == 0, "the report says no skill passed"
    claims = [
        f"xét {salary['skills_examined']} kỹ năng trên {salary['postings_in_sample']} tin",
        f"trên mỗi 10.000 tin tăng từ {dec(pooled['start_per_10k'])} (2022) lên "
        f"{dec(pooled['end_per_10k'])} (2025), tức {dec(pooled['ratio'])} lần",
        f"từ {dec(same['start_per_10k'])} lên {dec(same['end_per_10k'])}, tức "
        f"{dec(same['ratio'])} lần (n = {same['start_data_ai']} và "
        f"{same['end_data_ai']} tin Data/AI)",
        f"là {dec(same['change_per_10k'])} tin, khoảng "
        f"{dec(same['ci_low'])}–{dec(same['ci_high'])},",
    ]
    for found in (hanoi, hcm):
        interval = span(found["company_low"], found["company_high"])
        claims.append(f"{found['item']} {pct(found['share'])} (khoảng {interval})")
    claims.append(f"n = {count(hanoi['n'])}. Đổi")
    return claims


def quality_claims() -> list[str]:
    test = load("eval_test.json")
    measured = {(v["task"], v["metric"]): v for v in test["verdicts"]}
    values = {key: dec(v["value"], 3) for key, v in measured.items()}
    salary = next(v for (task, _), v in measured.items() if task == "salary")
    weighted = test["tasks"]["roles"]["data_ai_exact"]["weighted"]["recall"]
    total = row("c_structure_shares.csv", scenario="all", group="Tất cả Data/AI",
                dimension="role", item="Data Analyst")  # fmt: skip

    assert not salary["passed"], "the report says the salary reader missed its threshold"
    return [
        f"lấy từ {count(total['n'])} tin tuyển dụng",
        f"đúng {values['skills', 'precision']}, tìm được {values['skills', 'recall']}",
        f"từ {test['tasks']['roles']['n']} tiêu đề, chỉ tìm được {dec(weighted, 3)}.",
        f"đạt {dec(salary['value'], 3)}, dưới mức đặt ra {dec(salary['threshold'], 3)}",
    ]


def unexplained(text: str) -> list[str]:
    """Lines that still hold a digit once every checked figure has been removed."""
    claims = (
        skill_claims()
        + roadmap_claims()
        + entry_and_salary_claims()
        + market_claims()
        + quality_claims()
    )
    missing = [claim for claim in claims if claim not in text]
    assert not missing, f"figures that do not match the result files: {missing}"
    # Longest first, so that a short claim cannot break up a longer one.
    for known in sorted(claims + FIXED_TEXT, key=len, reverse=True):
        text = text.replace(known, " ")
    text = re.sub(r"(?m)^## \d\. ", "", text)
    return [line for line in text.splitlines() if re.search(r"\d", line)]


def test_every_number_in_the_report_matches_its_result_file():
    assert unexplained(REPORT.read_text(encoding="utf-8")) == []


def test_the_report_fits_in_two_pages():
    text = REPORT.read_text(encoding="utf-8")
    words = [token for token in text.split() if any(c.isalnum() for c in token)]

    assert MIN_WORDS <= len(words) <= MAX_WORDS, len(words)
