"""The web app, run headless: pages, states, URL choices and the headline numbers.

Numbers are compared with ``reports/results``, not with the published tables the app reads,
so a page that shows something else than the reports fails here.
"""

import importlib.util
import json
import shutil

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from vnjobs import config

APP = str(config.PROJECT_ROOT / "app" / "Home.py")
PAGES = {
    "roadmap": "app_pages/my_roadmap.py",
    "salary": "app_pages/salary.py",
    "overview": "app_pages/overview.py",
    "roles": "app_pages/roles.py",
    "skills": "app_pages/skills.py",
    "trust": "app_pages/trust.py",
}
PUBLISHED = config.PUBLISHED_DIR


def vn(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,")).replace("-", "−")


def percent(share: float) -> str:
    return vn(share * 100) + "%"


def result(name: str, **match: object) -> pd.Series:
    frame = pd.read_csv(config.RESULTS_DIR / f"{name}.csv", encoding="utf-8")
    for column, value in match.items():
        frame = frame[frame[column] == value]
    assert len(frame) == 1, (name, match, len(frame))
    return frame.iloc[0]


def open_page(page: str, **query: str) -> AppTest:
    st.cache_data.clear()
    app = AppTest.from_file(APP, default_timeout=30)
    app.query_params.update(query)
    app.run()
    if page != "roadmap":
        app.switch_page(PAGES[page])
        app.query_params.update(query)
        app.run()
    return app


def text_of(app: AppTest) -> str:
    """Everything a visitor can read, tables included."""
    parts = [e.value for kind in (app.title, app.header, app.subheader) for e in kind]
    parts += [e.value for kind in (app.markdown, app.caption, app.warning, app.info) for e in kind]
    parts += [e.value for e in app.metric]
    parts += [table.value.to_string() for table in app.table]
    return "\n".join(parts)


def assert_clean(app: AppTest) -> None:
    assert not app.exception, [e.value for e in app.exception]
    assert not app.error, [e.value for e in app.error]


@pytest.fixture
def published_copy(tmp_path, monkeypatch):
    """A copy of the published tables that a test may damage."""
    folder = tmp_path / "published"
    shutil.copytree(PUBLISHED, folder)
    monkeypatch.setattr(config, "PUBLISHED_DIR", folder)
    return folder


@pytest.mark.parametrize("page", PAGES)
def test_page_opens_with_answer_and_footer(page):
    app = open_page(page)

    assert_clean(app)
    assert len(app.title) == 1
    assert any(c.value == "TRẢ LỜI NGẮN" for c in app.caption)
    assert any("CC BY-NC 4.0" in c.value for c in app.caption)


def test_overview_numbers_match_reports():
    shown = text_of(open_page("overview"))

    measures = ("median_geometric", "median_arithmetic", "trimmed_mean_geometric")
    changes = [result("b_b1_changes", scenario="all", measure=m) for m in measures]
    real = [c["real_change_pct"] for c in changes]
    assert f"{vn(changes[0]['nominal_change_pct'])}%" in shown
    assert f"{vn(min(real))}% đến +{vn(max(real))}%" in shown

    latest = result("b_b3_entry_year", scenario="all", measure="full", period="2025")
    assert percent(latest["share"]) in shown


def one_year_result(scope: str, source: str, counting: str) -> pd.Series:
    match = {"scope": scope, "source_group": source, "counting": counting}
    return result("c_entry_one_year_by_source", **match)


def test_the_one_year_tables_show_both_ways_of_counting_for_both_groups():
    app = open_page("overview")

    tables = [t.value for t in app.table if "Đếm theo" in t.value.columns]
    assert len(tables) == 2
    for source, table in zip(("A", "C"), tables, strict=True):
        for scope, column in (("all", "Mọi ngành"), ("data_ai", "Data/AI")):
            for counting, cell in zip(("text", "all_signals"), table[column], strict=True):
                found = one_year_result(scope, source, counting)
                share = f"**{percent(found['share'])}**"
                assert cell.startswith(f"{share} ({vn(found['count'], 0)}/{vn(found['n'], 0)})")
                interval = (
                    f"khoảng {percent(found['company_low'])} đến {percent(found['company_high'])}"
                )
                assert (interval in cell) == (scope == "data_ai")


def test_what_the_one_year_text_says_about_the_tables_is_true():
    def share(scope: str, source: str, counting: str) -> float:
        return one_year_result(scope, source, counting)["share"]

    # "The order between Data/AI and every industry changes with the way of counting."
    assert share("data_ai", "A", "text") < share("all", "A", "text")
    assert share("data_ai", "A", "all_signals") > share("all", "A", "all_signals")
    # "Much lower in both groups" in source C.
    for scope in ("all", "data_ai"):
        for counting in ("text", "all_signals"):
            assert share(scope, "C", counting) < share(scope, "A", counting) / 2


def test_the_note_is_right_that_one_source_holds_most_current_data_ai_postings():
    everything = result("c_structure_scenarios", scenario="all")
    without_c = result("c_structure_scenarios", scenario="drop_C")

    assert without_c["n"] < everything["n"] / 2


@pytest.mark.parametrize("source", ["A", "C"])
def test_a_small_data_ai_sample_gets_no_share(published_copy, source):
    path = published_copy / "market_entry_one_year.csv"
    frame = pd.read_csv(path, encoding="utf-8")
    small = (frame["scope"] == "data_ai") & (frame["source_group"] == source)
    frame.loc[small, "n"] = 29
    frame.to_csv(path, index=False, encoding="utf-8")

    app = open_page("overview")

    assert_clean(app)
    tables = [t.value for t in app.table if "Đếm theo" in t.value.columns]
    assert list(tables["AC".index(source)]["Data/AI"]) == ["Chưa đủ 30 tin"] * 2


def test_roles_numbers_match_reports():
    shown = text_of(open_page("roles"))

    analyst = {"scenario": "all", "group": "Tất cả Data/AI", "dimension": "role"}
    assert percent(result("c_structure_shares", item="Data Analyst", **analyst)["share"]) in shown
    for role in ("AI/ML Engineer", "Data Analyst", "Data Engineer"):
        cell = result("c_salary_cells", scenario="all", breakdown="role", role=role)
        assert vn(cell["median"]) in shown
    disclosed = result("c_salary_disclosure", scenario="all", breakdown="all")
    assert f"{vn(disclosed['count'], 0)}/{vn(disclosed['n'], 0)}" in shown
    entry = result("c_entry_by_role", scenario="all", group="Data Analyst")
    assert percent(entry["share"]) in shown


def test_skills_numbers_match_reports():
    app = open_page("skills")
    shown = text_of(app)

    sql = result("c_skills_by_role", scenario="all", group="Data Analyst", skill="SQL")
    assert f"SQL có trong {percent(sql['share'])} tin" in shown
    summary = json.loads((config.RESULTS_DIR / "c5_summary.json").read_text(encoding="utf-8"))
    assert (
        f"{summary['raw_interval_excludes_zero']} kỹ năng trông như đi kèm lương khác: "
        f"so công bằng còn {summary['controlled_interval_excludes_zero']}, trừ việc thử nhiều "
        f"kỹ năng cùng lúc còn {summary['significant_after_adjustment']}"
    ) in shown
    assert "Chưa đủ bằng chứng" in shown


def test_trust_numbers_match_reports():
    shown = text_of(open_page("trust"))

    for group in ("all", "A"):
        change = result("a_a2_changes", source_group=group, end_year=2025)
        assert f"{vn(change['ratio'])} lần" in shown
    report = json.loads((config.RESULTS_DIR / "eval_test.json").read_text(encoding="utf-8"))
    recall = report["tasks"]["roles"]["data_ai_exact"]["weighted"]["recall"]
    assert vn(recall, 3) in shown
    assert "Không đạt" in shown and "0,970" in shown
    metrics = json.loads((config.RESULTS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    assert percent(metrics["web_gate"]["improvement"]) in shown
    assert percent(metrics["web_gate"]["coverage"]) in shown


def test_choosing_a_role_changes_the_answer_and_is_bound_to_the_url():
    app = open_page("skills")

    app.segmented_control(key="vi-tri").set_value("Data Engineer").run()

    assert_clean(app)
    assert any(s.value.startswith("Tin Data Engineer nhắc") for s in app.subheader)
    # The browser writes the address bar; headless, the binding itself is what can be checked.
    assert app.segmented_control(key="vi-tri").proto.query_param_key == "vi-tri"


def test_shared_link_opens_the_chosen_role():
    app = open_page("skills", **{"vi-tri": "AI/ML Engineer"})

    assert_clean(app)
    assert app.segmented_control(key="vi-tri").value == "AI/ML Engineer"


@pytest.mark.parametrize(
    ("page", "heading"),
    [("roles", "Xem kỹ: Data Analyst"), ("skills", "Tin Data Analyst nhắc")],
)
@pytest.mark.parametrize("value", ["<script>alert(1)</script>", "BI", ""])
def test_unknown_url_value_falls_back_to_the_default(page, heading, value):
    app = open_page(page, **{"vi-tri": value})

    assert_clean(app)
    headings = [e.value for kind in (app.header, app.subheader) for e in kind]
    assert any(h.startswith(heading) for h in headings), headings
    assert "<script>" not in text_of(app)


@pytest.mark.parametrize("page", PAGES)
def test_missing_folder_gives_a_plain_message(page, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PUBLISHED_DIR", tmp_path / "nothing-here")

    app = open_page(page)

    assert not app.exception
    assert "Chưa đọc được dữ liệu" in app.error[0].value
    assert any("CC BY-NC 4.0" in c.value for c in app.caption)


@pytest.mark.parametrize("damage", ["", "wrong,columns\n1,2\n"])
def test_damaged_file_gives_a_plain_message(published_copy, damage):
    (published_copy / "market_salary_change.csv").write_text(damage, encoding="utf-8")

    app = open_page("overview")

    assert not app.exception
    assert "Chưa đọc được dữ liệu" in app.error[0].value


def test_small_salary_sample_is_not_reported(published_copy):
    path = published_copy / "roles_salary.csv"
    frame = pd.read_csv(path, encoding="utf-8")
    frame.loc[(frame["breakdown"] == "role") & (frame["role"] == "Data Analyst"), "n"] = 12
    frame.to_csv(path, index=False, encoding="utf-8")

    app = open_page("roles")

    assert_clean(app)
    assert any("Chưa đủ 30 tin có lương cho Data Analyst" in w.value for w in app.warning)


def test_role_without_skills_says_so(published_copy):
    path = published_copy / "skills_by_role.csv"
    frame = pd.read_csv(path, encoding="utf-8")
    frame[frame["group"] != "Data Analyst"].to_csv(path, index=False, encoding="utf-8")

    app = open_page("skills")

    assert_clean(app)
    assert any("Chưa đủ 30 tin Data Analyst" in w.value for w in app.warning)


def test_numbers_are_written_the_vietnamese_way():
    spec = importlib.util.spec_from_file_location("app_fmt", config.PROJECT_ROOT / "app/ui/fmt.py")
    fmt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fmt)

    assert fmt.number(1234567.25, 1) == "1.234.567,2"
    assert fmt.signed(-0.02) == "0,0"
    assert fmt.change_pct(-2.280623) == "−2,3%"
    assert fmt.change_pct(0.751304) == "+0,8%"


@pytest.mark.parametrize("page", PAGES)
def test_every_page_shows_the_full_menu(page):
    # The menu is part of the page, not the drawer that stayed open over phone screens.
    app = open_page(page)

    assert_clean(app)
    assert [link.proto.label for link in app.get("page_link")][: len(PAGES)] == [
        "Lộ trình của tôi",
        "Ước lượng lương",
        "Toàn cảnh",
        "Nghề Data/AI",
        "Kỹ năng",
        "Có tin được không?",
    ]


@pytest.mark.parametrize("page", PAGES)
def test_every_page_says_what_the_site_is(page):
    counts = pd.read_csv(PUBLISHED / "market_entry_by_source.csv", encoding="utf-8")
    total = counts.loc[counts["source_group"] == "all, every year", "n"].iloc[0]

    app = open_page(page)

    assert_clean(app)
    assert any(m.value == "**Soi Tin Tuyển Dụng**" for m in app.markdown)
    assert any(f"Đọc {vn(total, 0)} tin tuyển dụng" in c.value for c in app.caption)
