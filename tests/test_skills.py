import re
import time
import unicodedata

import pytest

from vnjobs.evaluate.sample import SKILL_GROUPS, SKILLS
from vnjobs.skills import (
    extract_posting_skills,
    extract_skills,
    load_taxonomy,
    normalize_text,
)

TAXONOMY = load_taxonomy()


def names(text: str) -> set[str]:
    return {match.name for match in extract_skills(text)}


def test_taxonomy_lists_exactly_the_labelling_names_and_groups():
    assert sorted(TAXONOMY) == sorted(SKILLS)
    assert {name: skill.group for name, skill in TAXONOMY.items()} == {
        name: group for group, members in SKILL_GROUPS.items() for name in members
    }


@pytest.mark.parametrize("name", list(TAXONOMY))
def test_every_skill_has_both_kinds_of_example(name):
    assert TAXONOMY[name].examples_yes
    assert TAXONOMY[name].examples_no


@pytest.mark.parametrize(
    ("name", "text"),
    [(name, text) for name, skill in TAXONOMY.items() for text in skill.examples_yes],
)
def test_positive_example(name, text):
    assert name in names(text)


@pytest.mark.parametrize(
    ("name", "text"),
    [(name, text) for name, skill in TAXONOMY.items() for text in skill.examples_no],
)
def test_negative_example(name, text):
    assert name not in names(text)


def test_only_umbrella_terms_are_generic():
    assert {name for name, skill in TAXONOMY.items() if skill.generic} == {"AI", "NoSQL"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("SQL/Python/R", {"SQL", "Python", "R"}),
        ("Thành thạo C/C++", {"C", "C++"}),
        ("R, C, Go, Python", {"R", "C", "Go", "Python"}),
        ("Kỹ năng:\n- Python\n- R", {"Python", "R"}),
        ("SQL Server, MySQL, PostgreSQL", {"SQL Server", "MySQL", "PostgreSQL"}),
        ("Azure SQL Database", {"Azure"}),
        ("Cloud SQL", {"GCP"}),
        ("C#, .NET, Node.js, Vue.js", {"C#", ".NET", "Node.js", "Vue.js"}),
        ("Java,Python;AWS(S3)", {"Java", "Python", "AWS"}),
        ("fine- tuning và multi- agent", {"Fine-tuning", "AI Agents", "AI"}),
        ("Lương 500 ML, phòng R&D, bằng C, Go-live, Excellent, vitamin C", set()),
        ("Ai cũng có thể ứng tuyển, không phân biệt là ai", set()),
        ("AI CŨNG CÓ THỂ ỨNG TUYỂN", set()),
        ("ỨNG DỤNG AI VÀO SẢN XUẤT", {"AI"}),
        ("GitHub Copilot", set()),
        ("Xem tại example.com/python-guide hoặc abc.net", {"Python"}),
    ],
)
def test_text(text, expected):
    assert names(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Không yêu cầu Python", set()),
        ("Không cần biết Python, Java hoặc SQL", set()),
        ("Python is not required", set()),
        ("Không yêu cầu kinh nghiệm, biết Excel là lợi thế", {"Excel"}),
        ("Không cần biết Java. Thành thạo SQL", {"SQL"}),
        ("Ưu tiên biết Python", {"Python"}),
        ("Python không bắt buộc nhưng là điểm cộng", {"Python"}),
    ],
)
def test_negation(text, expected):
    assert names(text) == expected


def test_degree_clause_does_not_count_the_field_of_study():
    assert names("Tốt nghiệp chuyên ngành Thống kê, Trí tuệ nhân tạo, Học máy") == set()
    assert names("Cử nhân CNTT, có kinh nghiệm Machine Learning") == {"Machine Learning"}


@pytest.mark.parametrize("form", ["NFC", "NFD"])
def test_composed_and_decomposed_text_agree(form):
    text = unicodedata.normalize(form, "Học máy, trí tuệ nhân tạo và xử lý ảnh")
    assert names(text) == {"Machine Learning", "AI", "Computer Vision"}


def test_unaccented_vietnamese_aliases():
    assert names("hoc may, tri tue nhan tao, kho du lieu") == {
        "Machine Learning",
        "AI",
        "Data Warehouse",
    }


def test_odd_whitespace_and_invisible_characters():
    assert names("Power\u00a0BI, Py\u200bthon,\r\nMachine\tLearning") == {
        "Power BI",
        "Python",
        "Machine Learning",
    }


def test_positions_point_into_the_normalized_text():
    text = unicodedata.normalize("NFD", "Biết  SQL và Power BI")
    normalized = normalize_text(text)
    matches = extract_skills(text)
    assert [normalized[m.start : m.end] for m in matches] == ["SQL", "Power BI"]
    assert [m.matched for m in matches] == ["SQL", "Power BI"]


def test_posting_skills_are_distinct_sorted_and_tolerate_missing_parts():
    assert extract_posting_skills("SQL và Python", "Python, Excel") == ("Excel", "Python", "SQL")
    assert extract_posting_skills(None, None) == ()
    assert extract_posting_skills("", "Excel") == ("Excel",)
    assert extract_skills("") == ()


def test_package_does_not_depend_on_the_rest_of_the_project():
    source = (__import__("vnjobs.skills.extract").skills.extract).__file__
    with open(source, encoding="utf-8") as handle:
        imports = re.findall(r"^(?:from|import) (\S+)", handle.read(), re.MULTILINE)
    assert not [name for name in imports if name.startswith("vnjobs")]


@pytest.mark.parametrize(
    "unit",
    ["a ", "power ", "không yêu cầu, ", "R, ", "SQL Server ", "- ", "c" * 7 + " ", "AI\n"],
)
def test_hostile_input_finishes_quickly(unit):
    text = unit * (100_000 // len(unit))
    started = time.perf_counter()
    extract_skills(text)
    assert time.perf_counter() - started < 5
