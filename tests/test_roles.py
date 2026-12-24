"""Behaviour of the role rules on invented titles."""

import time
import unicodedata

import pytest

from vnjobs.evaluate.sample import ROLES
from vnjobs.roles import OTHER, ROLE_NAMES, classify_title
from vnjobs.roles.classify import RULES, load_rules, normalize

DECIDING = {rule.name for rule in RULES.exclusions + RULES.roles + RULES.reasons}


def _examples(kind: str):
    return [
        pytest.param(rule, title, id=f"{rule.name}-{index}")
        for rule in RULES.all_rules
        for index, title in enumerate(getattr(rule, kind))
    ]


def test_role_names_match_the_labelled_sample():
    assert set(ROLE_NAMES) == set(ROLES)
    assert len(ROLE_NAMES) == len(ROLES)


def test_every_rule_has_both_kinds_of_example():
    assert all(rule.match and rule.no_match for rule in RULES.all_rules)


@pytest.mark.parametrize(("rule", "title"), _examples("match"))
def test_rule_matches_its_examples(rule, title):
    assert rule.applies(normalize(title))


@pytest.mark.parametrize(("rule", "title"), _examples("match"))
def test_example_is_decided_by_its_rule_or_a_higher_role(rule, title):
    result = classify_title(title)

    if rule.role is None:
        assert result.role == OTHER
        if rule.name in DECIDING or result.rule not in DECIDING:
            assert result.rule == rule.name
    else:
        assert rule.role in result.matched_roles
        assert ROLE_NAMES.index(result.role) <= ROLE_NAMES.index(rule.role)


@pytest.mark.parametrize(("rule", "title"), _examples("no_match"))
def test_rule_rejects_its_counter_examples(rule, title):
    assert not rule.applies(normalize(title))


@pytest.mark.parametrize(
    ("title", "role"),
    [
        ("Data Engineer / BI", "Data Engineer"),
        ("Data Scientist / Data Engineer", "Data Engineer"),
        ("Data Scientist / Machine Learning", "Data Scientist"),
        ("Data Analyst / BI Developer", "BI"),
        ("DBA kiêm Data Engineer", "Database Administrator"),
        ("Data Scientist, AI Engineer", "Data Scientist"),
        ("AI Engineer / BI Developer", "AI/ML Engineer"),
        ("Business Analyst kiêm BI", "BI"),
        ("Nhập liệu và Data Analyst", "Data Analyst"),
        ("Trưởng nhóm Fresher Data Analyst", "Data Analyst"),
    ],
)
def test_combined_titles_follow_the_priority(title, role):
    assert classify_title(title).role == role


@pytest.mark.parametrize(
    "title",
    [
        "Chuyên Viên Phân Tích Dữ Liệu",
        "chuyen vien phan tich du lieu",
        "CHUYÊN VIÊN PHÂN TÍCH DỮ LIỆU",
        unicodedata.normalize("NFD", "Chuyên Viên Phân Tích Dữ Liệu"),
        "Phân-Tích Dữ Liệu (Hà Nội) - Lương 15-20 triệu, SL: 02 - Công ty Mẫu",
    ],
)
def test_spelling_variants_give_the_same_role(title):
    assert classify_title(title).role == "Data Analyst"


@pytest.mark.parametrize(
    ("title", "rule"),
    [
        ("Nhân viên bán hàng, data có sẵn", "sales_lead_data"),
        ("Kỹ sư điện Data Center", "data_centre"),
        ("Nhân viên nhập liệu", "data_entry"),
        ("Giảng viên ngành Khoa học dữ liệu", "teaching"),
        ("Data Intern", "data_job_unclear"),
        ("Nhân viên lễ tân", "no_data_ai_keyword"),
        ("", "empty_title"),
        (None, "empty_title"),
        ("!!! ---", "empty_title"),
    ],
)
def test_other_always_names_the_reason(title, rule):
    result = classify_title(title)

    assert (result.role, result.rule, result.matched_roles) == (OTHER, rule, ())


@pytest.mark.parametrize("title", ["Kế toán tại Ái Tử", "Nhân viên tại Uông Bí (bí)"])
def test_accented_words_are_not_read_as_abbreviations(title):
    assert classify_title(title).role == OTHER


def test_long_titles_are_classified_quickly():
    titles = ["data " * 2000, "quan tri " * 2000, "ai ky su " * 2000, "công ty " * 2000]
    started = time.perf_counter()

    for title in titles:
        classify_title(title)

    assert time.perf_counter() - started < 5


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("name: dba_title", "unique"),
        ("role: Unknown", "priority"),
    ],
)
def test_broken_rule_files_are_rejected(tmp_path, change, message):
    rule = "{name: %s, role: %s, pattern: x, match: [x], no_match: [y]}"
    first = rule % ("dba_title", "A")
    second = rule % (("dba_title", "A") if "name" in change else ("other", "Unknown"))
    path = tmp_path / "rules.yaml"
    path.write_text(
        "priority: [A]\nfragments: {}\nexclusions: []\nmasks: []\nreasons: []\n"
        f"roles:\n  - {first}\n  - {second}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match=message):
        load_rules(path)
