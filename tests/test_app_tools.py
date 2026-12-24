"""The two pages a visitor uses on their own profile: the skill roadmap and the salary range."""

import json
import shutil

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from vnjobs import config
from vnjobs.salary_model import predict

APP = str(config.PROJECT_ROOT / "app" / "Home.py")
SALARY = "app_pages/salary.py"
PUBLISHED = config.PUBLISHED_DIR


def vn(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def open_roadmap(**query: object) -> AppTest:
    st.cache_data.clear()
    st.cache_resource.clear()
    app = AppTest.from_file(APP, default_timeout=60)
    app.query_params.update(query)
    return app.run()


def open_salary(**query: object) -> AppTest:
    """The query is set before the landing page runs, as when a link is opened."""
    app = open_roadmap(**query)
    app.switch_page(SALARY)
    app.query_params.update(query)
    return app.run()


def text_of(app: AppTest) -> str:
    kinds = (app.title, app.header, app.subheader, app.markdown, app.caption, app.warning, app.info)
    parts = [element.value for kind in kinds for element in kind]
    parts += [table.value.to_string() for table in app.table]
    return "\n".join(parts)


def steps_of(app: AppTest) -> list[str]:
    """The skills of the short answer, in order."""
    found = [m.value for m in app.markdown if m.value.startswith("**") and "\\. " in m.value]
    return [value.strip("*").split("\\. ", 1)[1] for value in found]


def assert_clean(app: AppTest) -> None:
    assert not app.exception, [e.value for e in app.exception]
    assert not app.error, [e.value for e in app.error]


@pytest.fixture
def published_copy(tmp_path, monkeypatch):
    folder = tmp_path / "published"
    shutil.copytree(PUBLISHED, folder)
    monkeypatch.setattr(config, "PUBLISHED_DIR", folder)
    return folder


def rewrite(path, change) -> None:
    frame = pd.read_csv(path, encoding="utf-8")
    change(frame).to_csv(path, index=False, encoding="utf-8")


def test_landing_page_is_the_roadmap_and_answers_without_any_input():
    app = open_roadmap()

    assert_clean(app)
    assert app.title[0].value == "Nên học kỹ năng gì tiếp theo?"
    assert steps_of(app) == ["SQL", "Excel", "Power BI"]
    assert "Đáp ứng 53/244 tin Data Analyst" in text_of(app)
    assert "bước đệm: vẫn 0 tin" in text_of(app)
    assert "không phải xác suất trúng tuyển" in text_of(app)


def test_held_skills_from_a_shared_link_change_the_path():
    app = open_roadmap(co=["Excel", "SQL"])

    assert_clean(app)
    assert steps_of(app) == ["Power BI", "Tableau", "Python"]
    assert "Đáp ứng 100/244" in text_of(app)
    assert app.pills[0].value == ["SQL", "Excel"] or app.pills[0].value == ["Excel", "SQL"]


def test_ticking_a_skill_updates_the_answer_and_the_url():
    app = open_roadmap()

    app.pills(key="nhanh-co").set_value(["SQL", "Excel"]).run()

    assert_clean(app)
    assert steps_of(app) == ["Power BI", "Tableau", "Python"]
    assert sorted(app.query_params["co"]) == ["Excel", "SQL"]


@pytest.mark.parametrize("skill", ["C++", "C#", "CI/CD"])
def test_skill_names_with_symbols_can_be_shared(skill):
    app = open_roadmap(co=[skill])

    assert_clean(app)
    assert app.multiselect(key="them-co").value == [skill]


def test_unknown_and_generic_url_values_are_ignored():
    app = open_roadmap(**{"co": ["<script>alert(1)</script>", "AI"], "vi-tri": "Boss"})

    assert_clean(app)
    assert steps_of(app) == ["SQL", "Excel", "Power BI"]
    assert "<script>" not in text_of(app)
    assert "AI" not in app.multiselect(key="them-co").options


@pytest.mark.parametrize("role", ["BI", "Database Administrator"])
def test_role_with_few_postings_gets_no_suggestion(role):
    app = open_roadmap(**{"vi-tri": role})

    assert_clean(app)
    assert steps_of(app) == []
    assert f"Chưa đủ tin để gợi ý cho {role}" in text_of(app)


@pytest.mark.parametrize(
    ("role", "settled"),
    [
        ("Data Analyst", True),
        ("Data Engineer", True),
        ("Data Scientist", False),
        ("AI/ML Engineer", True),
    ],
)
def test_certainty_is_stated_per_role(role, settled):
    shown = text_of(open_roadmap(**{"vi-tri": role}))

    stability = pd.read_csv(config.RESULTS_DIR / "roadmap_stability.csv", encoding="utf-8")
    lowest = stability[stability["role"] == role].min(numeric_only=True)
    assert f"kỹ năng đầu tiên giữ nguyên {vn(lowest['share_same_first'] * 100, 0)}% số" in shown
    assert f"cả ba kỹ năng giữ nguyên {vn(lowest['share_same_set'] * 100, 0)}% số" in shown
    assert ("gần ngang nhau" in shown) is not settled
    assert "Power BI hoặc Tableau" in shown


@pytest.mark.parametrize(("role", "warned"), [("Data Analyst", False), ("Data Engineer", True)])
def test_page_says_when_three_skills_are_not_enough(role, warned):
    shown = text_of(open_roadmap(**{"vi-tri": role, "co": ["SQL", "Excel"]}))

    assert ("Ba kỹ năng **chưa đủ**" in shown) is warned


def test_every_skill_held_leaves_nothing_to_add():
    catalog = pd.read_csv(PUBLISHED / "skill_catalog.csv", encoding="utf-8")

    app = open_roadmap(co=catalog.loc[~catalog["is_generic"], "skill"].tolist())

    assert_clean(app)
    assert "Không còn kỹ năng nào" in text_of(app)
    assert any("gần hết" in info.value for info in app.info)


@pytest.mark.parametrize("name", ["roadmap_postings.parquet", "skill_catalog.csv"])
def test_missing_roadmap_file_gives_a_plain_message(published_copy, name):
    (published_copy / name).unlink()

    app = open_roadmap()

    assert not app.exception
    assert "Chưa đọc được dữ liệu" in app.error[0].value


def test_salary_numbers_are_those_of_the_model():
    app = open_salary(**{"vi-tri": "Data Analyst", "kn": "1", "co": ["SQL", "Excel"]})

    assert_clean(app)
    estimate = predict.load_model(PUBLISHED).predict("Data Analyst", 1, None, ["SQL", "Excel"])
    shown = text_of(app)
    assert estimate.is_reportable
    assert f"{vn(estimate.low)}–{vn(estimate.high)}" in shown
    assert f"khoảng {vn(estimate.middle)} triệu" in shown
    assert f"{vn(estimate.n_similar, 0)} tin tương tự" in shown
    assert "không phải tác dụng" in shown


def test_salary_shows_the_actual_cell_and_its_limits():
    shown = text_of(open_salary())

    cells = pd.read_csv(config.RESULTS_DIR / "c_salary_cells.csv", encoding="utf-8")
    cell = cells[
        (cells["scenario"] == "all")
        & (cells["breakdown"] == "role_experience")
        & (cells["role"] == "Data Analyst")
        & (cells["experience_band"] == "Không yêu cầu hoặc dưới 1 năm")
    ].iloc[0]
    assert f"từ {vn(cell['p25'])} đến {vn(cell['p75'])} triệu (n = {cell['n']})" in shown
    assert "không dùng để định giá một người" in shown
    assert "khoảng 8 trong 10" in shown
    assert "chưa đủ bằng chứng" in shown
    assert "Với AI/ML Engineer, khoảng này chỉ phủ **67,5%** trên 40 tin" in shown
    assert "đoán thấp" in shown


def test_salary_with_too_few_similar_postings_gives_no_number():
    app = open_salary(**{"kn": "5", "tinh": "Đà Nẵng"})
    app.segmented_control(key="vi-tri").set_value("BI").run()

    assert_clean(app)
    shown = text_of(app)
    assert "Quá ít tin tương tự" in shown
    assert "Số ở giữa" not in shown
    assert "Chưa đủ 30 tin BI" in shown


def test_salary_ignores_unknown_url_values():
    app = open_salary(**{"vi-tri": "<b>", "kn": "99", "tinh": "Atlantis", "co": ["Magic"]})

    assert_clean(app)
    assert app.selectbox(key="chon-kn").value == "0"
    assert app.selectbox(key="chon-tinh").value == ""
    assert "Atlantis" not in text_of(app)


def test_salary_falls_back_to_published_percentiles(published_copy):
    path = published_copy / "model_metrics.json"
    metrics = json.loads(path.read_text(encoding="utf-8"))
    metrics["web_gate"]["passed"] = False
    path.write_text(json.dumps(metrics), encoding="utf-8")
    (published_copy / "salary_model.joblib").unlink()  # the lookup must not need it

    app = open_salary()

    assert_clean(app)
    shown = text_of(app)
    assert "chưa đạt điều kiện đăng" in shown
    assert "Trung vị: 13,0 triệu" in shown
    assert "Số ở giữa" not in shown


def test_salary_lookup_without_enough_postings(published_copy):
    path = published_copy / "model_metrics.json"
    metrics = json.loads(path.read_text(encoding="utf-8"))
    metrics["web_gate"]["passed"] = False
    path.write_text(json.dumps(metrics), encoding="utf-8")
    rewrite(published_copy / "roles_salary.csv", lambda f: f.assign(n=12))

    app = open_salary()

    assert_clean(app)
    assert "Chưa đủ 30 tin có lương" in text_of(app)


@pytest.mark.parametrize("damage", [None, b"not a model"])
def test_salary_without_a_usable_model_gives_a_plain_message(published_copy, damage):
    path = published_copy / "salary_model.joblib"
    path.unlink()
    if damage:
        path.write_bytes(damage)

    app = open_salary()

    assert not app.exception
    assert "Chưa đọc được dữ liệu" in app.error[0].value
