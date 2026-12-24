"""Run ``build`` on the fixture and compare the enrichment with the hand-made answers.

All example sentences and titles below are invented.
"""

import hashlib
import json
import shutil
import unicodedata
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
import pytest
from fixtures.build import FIXTURE_DIR, write_fixtures

from vnjobs import VnjobsError, build, config, enrich

EXPECTED = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))
KEPT = {p["id"]: p for p in EXPECTED["postings"] if p["kept"]}
CONTROLS = {"control_counts": EXPECTED["totals"]["by_year"]}

# The answers were written before an exchange rate was chosen and leave the monthly value of
# these two dollar salaries empty. The values below are computed by hand from the rate:
# "4000 usd", and the geometric middle of "800 - 900 usd", at 26,388 dong.
USD_MONTHLY_MILLION = {502: 4000 * 0.026388, 503: (800 * 900) ** 0.5 * 0.026388}

# Known differences from the answers, pinned so that fixing either side makes a test fail here.
ROLE_DIFFERENCES: dict[int, dict] = {}
# 511: the description says "kho dữ liệu", which the taxonomy reads as Data Warehouse; the
# answer leaves it out.
EXTRA_SKILLS = {511: ["Data Warehouse"]}

TABLES = ("posting_enrichment", "posting_province", "posting_skill", "skill")


# --- Entry level rules -------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Chưa có kinh nghiệm sẽ được đào tạo từ đầu.",
        "Chua co kinh nghiem se duoc dao tao",
        unicodedata.normalize("NFD", "Không yêu cầu kinh nghiệm."),
        "KHÔNG CẦN KINH NGHIỆM, chỉ cần chăm chỉ",
        "- Không cần có kinh nghiệm làm việc",
        "Kinh nghiệm: không yêu cầu",
        "Có kinh nghiệm từ 1 năm (chưa có sẽ được đào tạo)",
        "Không có kinh nghiệm vẫn được nhận vào học việc",
        "Chưa biết nghề sẽ được hướng dẫn tận tay",
        "Chấp nhận sinh viên mới ra trường",
        "Ứng viên vừa tốt nghiệp đều phù hợp",
        "Chào đón các bạn fresher",
        "No prior experience required.",
        "Ko yêu cầu kinh nghiệm",
        "Chưa có tay nghề được đào tạo",
        "Nhận đào tạo sinh viên mới ra trường",
        "Chưa có kinh nghiệm được đào tạo, không nhận làm bán thời gian",
        "Không nhận làm thêm, nhận sinh viên mới ra trường",
    ],
)
def test_text_that_invites_newcomers(text):
    assert enrich.text_accepts_no_experience(text)


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "Không nhận người chưa có kinh nghiệm.",
        "Không tuyển sinh viên mới ra trường",
        "Công ty không chấp nhận ứng viên chưa có kinh nghiệm",
        "Ứng viên chưa có kinh nghiệm vui lòng không ứng tuyển",
        "Fresher xin đừng nộp hồ sơ",
        "Ko nhận người chưa có kinh nghiệm",
        "Kinh nghiệm bán hàng là một lợi thế",
        "Ít nhất 1 năm kinh nghiệm kế toán",
        "Không yêu cầu kinh nghiệm quản lý",
        "Không cần kinh nghiệm trong ngành bất động sản",
        "Đào tạo và kèm cặp các bạn fresher trong nhóm",
        "Không yêu cầu bằng cấp",
    ],
)
def test_text_that_does_not_invite_newcomers(text):
    assert not enrich.text_accepts_no_experience(text)


@pytest.mark.parametrize(
    "title",
    [
        "Thực Tập Sinh Kế Toán",
        "thuc tap sinh marketing",
        "Data Analyst Intern",
        "Summer Internship Program",
        "Fresher Java",
        "Quản lý kho / Thực tập sinh kho",
        "Thực tập sinh đào tạo",
        "Chương trình đào tạo thực tập sinh",
    ],
)
def test_title_of_a_newcomer(title):
    assert enrich.title_names_newcomer(title)


@pytest.mark.parametrize(
    "title",
    [
        None,
        "Internal Auditor",
        "International Sales Executive",
        "Trưởng nhóm đào tạo thực tập sinh",
        "Chuyên viên phụ trách hướng dẫn thực tập sinh",
        "Intern Coordinator",
        "Nhân viên vận hành Internet",
    ],
)
def test_title_of_someone_else(title):
    assert not enrich.title_names_newcomer(title)


@pytest.mark.parametrize(
    ("job_type", "expected"),
    [("Thực tập", True), (" thực tập ", True), ("Toàn thời gian", False), (None, False)],
)
def test_job_type_of_an_internship(job_type, expected):
    assert enrich.job_type_is_internship(job_type) is expected


# --- The whole build on the fixture ------------------------------------------


def use_folders(monkeypatch, raw: Path, warehouse: Path, interim: Path) -> None:
    monkeypatch.setenv(config.RAW_ENV_VAR, str(raw))
    monkeypatch.setenv(config.WAREHOUSE_ENV_VAR, str(warehouse))
    monkeypatch.setenv(config.INTERIM_ENV_VAR, str(interim))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    folder = tmp_path_factory.mktemp("enrich")
    write_fixtures(folder / "raw")
    with pytest.MonkeyPatch.context() as monkeypatch:
        use_folders(monkeypatch, folder / "raw", folder / "x.duckdb", folder / "interim")
        config.WORK_DIR.mkdir(parents=True, exist_ok=True)
        build.run(CONTROLS)
    return folder


@pytest.fixture
def copy(built, tmp_path, monkeypatch):
    """A private copy of the built folders, for tests that break something."""
    shutil.copytree(built / "raw", tmp_path / "raw")
    shutil.copytree(built / "interim" / "enrich", tmp_path / "interim" / "enrich")
    shutil.copy(built / "x.duckdb", tmp_path / "x.duckdb")
    use_folders(monkeypatch, tmp_path / "raw", tmp_path / "x.duckdb", tmp_path / "interim")
    return tmp_path


def read(folder: Path, name: str) -> list[dict]:
    return pq.read_table(folder / "interim" / "enrich" / f"{name}.parquet").to_pylist()


def digests(folder: Path) -> dict[str, str]:
    files = (folder / "interim" / "enrich").iterdir()
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


@pytest.fixture(scope="module")
def postings(built) -> dict[int, dict]:
    rows = read(built, "posting_enrichment")
    assert len(rows) == len(KEPT)
    return {row["id"]: row for row in rows}


def test_one_row_per_deduplicated_posting(postings):
    assert set(postings) == set(KEPT)


@pytest.mark.parametrize(
    ("column", "answer"),
    [
        ("salary_status", lambda p: p["salary"]["status"]),
        ("salary_min", lambda p: p["salary"]["min"]),
        ("salary_max", lambda p: p["salary"]["max"]),
        ("salary_currency", lambda p: p["salary"]["currency"]),
        ("salary_period", lambda p: p["salary"]["period"]),
        ("is_one_sided", lambda p: p["salary"]["is_one_sided"]),
        ("experience_min", lambda p: p["experience"]["min"]),
        ("experience_max", lambda p: p["experience"]["max"]),
        ("is_entry_level", lambda p: p["is_entry_level"]),
        ("is_tech", lambda p: p["is_tech"]),
        ("role", lambda p: p["role"]),
    ],
)
def test_posting_column_matches_the_answers(postings, column, answer):
    expected = {key: answer(posting) for key, posting in KEPT.items()}
    for key, values in ROLE_DIFFERENCES.items():
        if column in values:
            assert expected[key] != values[column]
            expected[key] = values[column]

    assert {key: row[column] for key, row in postings.items()} == expected


def test_monthly_salary_matches_the_answers(postings):
    expected = {key: p["monthly_million_vnd"] for key, p in KEPT.items()}
    assert [key for key, p in KEPT.items() if p["salary_note"] == "no_exchange_rate"] == list(
        USD_MONTHLY_MILLION
    )
    expected.update(USD_MONTHLY_MILLION)

    for key, value in expected.items():
        actual = postings[key]["monthly_million_vnd"]
        assert actual == (None if value is None else pytest.approx(value, abs=0.001)), key


def test_provinces_match_the_answers(built):
    actual: dict[int, list] = {}
    for row in read(built, "posting_province"):
        share = (row["province"], round(row["weight"], 6), sorted(row["old_provinces"]))
        actual.setdefault(row["id"], []).append(share)

    assert {key: sorted(shares) for key, shares in actual.items()} == {
        key: sorted(
            (s["province"], s["weight"], sorted(s["old_provinces"])) for s in p["provinces"]
        )
        for key, p in KEPT.items()
    }


def test_skills_match_the_answers(built):
    rows = read(built, "posting_skill")
    actual: dict[int, list[str]] = {key: [] for key in KEPT}
    for row in rows:
        actual[row["id"]].append(row["skill"])

    assert {key: sorted(names) for key, names in actual.items()} == {
        key: sorted(p["skills"] + EXTRA_SKILLS.get(key, [])) for key, p in KEPT.items()
    }
    assert all(row["in_description"] or row["in_requirements"] for row in rows)
    assert {row["skill"] for row in rows} <= {row["skill"] for row in read(built, "skill")}


def test_skill_section_flags_follow_the_text(built):
    with duckdb.connect(str(built / "x.duckdb"), read_only=True) as connection:
        texts = {
            row[0]: row[1:] for row in connection.execute("select * from stg_tech_text").fetchall()
        }

    for row in read(built, "posting_skill"):
        for flag, text in zip(("in_description", "in_requirements"), texts[row["id"]], strict=True):
            found = {match.name for match in enrich.extract.extract_skills(text or "")}
            assert row[flag] == (row["skill"] in found)


def test_entry_level_is_the_union_of_its_reasons(postings):
    for row in postings.values():
        reasons = (
            row["entry_from_experience"],
            row["entry_from_title"],
            row["entry_from_job_type"],
            row["entry_from_text"],
        )
        assert row["is_entry_level"] == any(reasons)
        one_year = row["experience_min"] == 1 and row["experience_max"] == 1
        assert (row["entry_from_text"] is not None) == one_year


def test_outputs_hold_no_posting_text_or_company(built):
    columns = {
        name: pq.read_schema(built / "interim" / "enrich" / f"{name}.parquet").names
        for name in TABLES
    }
    forbidden = {"job_title", "company_name", "location", "job_description", "requirements"}

    assert not forbidden & {column for names in columns.values() for column in names}


def test_rerun_writes_identical_files(copy):
    before = digests(copy)

    enrich.run()

    assert digests(copy) == before
    assert sorted(before) == sorted(f"{name}.parquet" for name in TABLES)
    assert [path.name for path in (copy / "interim").iterdir()] == ["enrich"]


# --- Failures ----------------------------------------------------------------


def assert_fails_and_keeps_outputs(folder: Path, message: str, action=enrich.run) -> None:
    before = digests(folder)

    with pytest.raises(VnjobsError, match=message):
        action()

    assert digests(folder) == before
    assert not list((folder / "interim").glob(".enrich*"))


@pytest.mark.parametrize("action", [enrich.run, build.run])
def test_missing_raw_file(copy, action):
    (copy / "raw" / "tinix.parquet").unlink()

    assert_fails_and_keeps_outputs(copy, "run `vnjobs ingest`", action)


def test_missing_warehouse(copy):
    (copy / "x.duckdb").unlink()

    assert_fails_and_keeps_outputs(copy, "run `vnjobs build`")


def test_raw_file_from_other_data(copy):
    raw_file = copy / "raw" / "tinix.parquet"
    pq.write_table(pq.read_table(raw_file).slice(0, 1), raw_file)

    assert_fails_and_keeps_outputs(copy, "different data")


def test_unreadable_raw_file(copy):
    (copy / "raw" / "tinix.parquet").write_bytes(b"not parquet")

    assert_fails_and_keeps_outputs(copy, "enrichment failed")


def test_data_ai_posting_outside_the_candidates(copy):
    with duckdb.connect(str(copy / "x.duckdb")) as connection:
        connection.execute("update stg_postings set is_tech_candidate = false")

    assert_fails_and_keeps_outputs(copy, "not technology candidates")


def test_failed_publication_keeps_the_previous_folder(copy, monkeypatch):
    real_replace = enrich.os.replace

    def replace(source, destination):
        if Path(destination).name == "enrich" and not str(source).endswith(".old"):
            raise PermissionError("file in use")
        real_replace(source, destination)

    monkeypatch.setattr(enrich.os, "replace", replace)

    assert_fails_and_keeps_outputs(copy, "file in use")


def test_missing_dbt_says_how_to_install_it(monkeypatch):
    monkeypatch.setattr(build.importlib.util, "find_spec", lambda name: None)

    with pytest.raises(VnjobsError, match="uv sync"):
        build.run()


def test_dbt_failure_is_reported_and_stops_the_build(copy, monkeypatch, capsys):
    wrong = {year: dict(counts) for year, counts in CONTROLS["control_counts"].items()}
    wrong["2022"]["deduplicated"] += 1
    monkeypatch.setattr(enrich, "run", lambda: pytest.fail("enrich ran after a failed step"))

    with pytest.raises(VnjobsError, match="dbt staging failed: .*assert_control_counts"):
        build.run({"control_counts": wrong})

    assert "assert_control_counts" in capsys.readouterr().err


# --- Marts -------------------------------------------------------------------

SOURCES = """
version: 2
sources:
  - name: interim
    tables:
      - name: posting_enrichment
        config:
          meta:
            external_location: >-
              read_parquet('{{ env_var('VNJOBS_INTERIM_DIR') }}/enrich/posting_enrichment.parquet')
        columns:
          - name: id
            data_tests: [unique]
"""


def test_marts_run_after_enrichment_once_they_exist(built, tmp_path, monkeypatch, capsys):
    project = tmp_path / "dbt"
    shutil.copytree(config.DBT_DIR, project, ignore=shutil.ignore_patterns("target", "logs"))
    (project / "models" / "marts").mkdir(exist_ok=True)
    (project / "models" / "marts" / "probe_sources.yml").write_text(SOURCES, encoding="utf-8")
    (project / "models" / "marts" / "probe_mart.sql").write_text(
        "select id from {{ source('interim', 'posting_enrichment') }}", encoding="utf-8"
    )
    monkeypatch.setattr(config, "DBT_DIR", project)
    # A new interim folder: staging would fail here if it touched the marts or their source.
    use_folders(monkeypatch, built / "raw", tmp_path / "x.duckdb", tmp_path / "interim")

    build.run(CONTROLS)

    assert "build: dbt marts: PASS=" in capsys.readouterr().out
    with duckdb.connect(str(tmp_path / "x.duckdb"), read_only=True) as connection:
        count = connection.execute("select count(*) from probe_mart").fetchall()[0][0]
    assert count == len(KEPT)
