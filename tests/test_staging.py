"""Run the staging models with real dbt on the fixture and compare with the expected answers."""

import json
import os
import subprocess
import sys
import unicodedata
from dataclasses import asdict
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml
from fixtures.build import FIXTURE_DIR, POSTINGS_SCHEMA, write_fixtures

from vnjobs import build, config

EXPECTED = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))
KEPT = {p["id"]: p for p in EXPECTED["postings"] if p["kept"]}

# Extra made-up titles for the candidate filter, kept apart from the fixture by their year.
PROBE_YEAR = 2030
HINTED_TITLES = (
    "Nhan vien phan tich du lieu",
    unicodedata.normalize("NFD", "Chuyên viên phân tích dữ liệu"),
    "DA - phòng thử nghiệm",
    "Chuyên viên BI",
    "Tuyển DBA ca đêm",
    "Kỹ sư ML",
    "Senior DS",
    "Chuyên viên Trí Tuệ Nhân Tạo",
    "Kỹ sư học máy",
    "Power BI Developer",
)
UNHINTED_TITLES = (
    "Công nhân may và học may",
    "Đa năng phục vụ quán",
    "Nhân viên kinh doanh bao bì",
    "Thợ sơn cửa gỗ",
)


def add_probe_rows(postings_path: Path) -> None:
    rows = [
        {
            **dict.fromkeys(POSTINGS_SCHEMA.names),
            "id": 9000 + number,
            "job_title": title,
            "year": PROBE_YEAR,
        }
        for number, title in enumerate(HINTED_TITLES + UNHINTED_TITLES)
    ]
    probes = pa.Table.from_pylist(rows, schema=POSTINGS_SCHEMA)
    pq.write_table(pa.concat_tables([pq.read_table(postings_path), probes]), postings_path)


def control_counts() -> dict:
    probes = len(HINTED_TITLES + UNHINTED_TITLES)
    counts = dict(EXPECTED["totals"]["by_year"])
    counts[str(PROBE_YEAR)] = {
        "raw": probes,
        "deduplicated": probes,
        "group_a": 0,
        "group_b": 0,
        "group_c": probes,
    }
    return counts


def run_dbt(
    command: str, work: Path, warehouse: str, raw_dir: Path | None, variables: dict | None = None
) -> subprocess.CompletedProcess:
    environment = {**os.environ, config.WAREHOUSE_ENV_VAR: str(work / warehouse)}
    environment.pop("VNJOBS_RAW_DIR", None)
    if raw_dir is not None:
        environment["VNJOBS_RAW_DIR"] = str(raw_dir)
    arguments = [sys.executable, "-m", "dbt.cli.main", "--no-use-colors", command]
    arguments += ["--project-dir", str(config.DBT_DIR), "--profiles-dir", str(config.DBT_DIR)]
    arguments += ["--target-path", str(work / "target"), "--log-path", str(work / "logs")]
    if command == "build":
        arguments += ["--exclude", *build.MARTS_SELECTION]
    if variables is not None:
        arguments += ["--vars", json.dumps(variables)]
    # Run outside the project so that nothing depends on the current directory.
    return subprocess.run(
        arguments, cwd=work, env=environment, capture_output=True, text=True, encoding="utf-8"
    )


@pytest.fixture(scope="module")
def work(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("staging")
    postings_path, _ = write_fixtures(folder / "raw")
    add_probe_rows(postings_path)
    config.WORK_DIR.mkdir(parents=True, exist_ok=True)
    return folder


@pytest.fixture(scope="module")
def warehouse(work):
    result = run_dbt(
        "build", work, "staging.duckdb", work / "raw", {"control_counts": control_counts()}
    )
    assert result.returncode == 0, result.stdout + result.stderr
    with duckdb.connect(str(work / "staging.duckdb"), read_only=True) as connection:
        yield connection


def rows(connection, query: str) -> list[tuple]:
    return connection.execute(query).fetchall()


def test_control_numbers_match_config():
    project = yaml.safe_load((config.DBT_DIR / "dbt_project.yml").read_text(encoding="utf-8"))

    declared = project["vars"]["control_counts"]

    assert declared == {year: asdict(c) for year, c in config.POSTINGS_BY_YEAR.items()}


def test_source_group_of_every_raw_posting(warehouse):
    actual = rows(
        warehouse, f"select id, source_group from stg_posting_keys where year<{PROBE_YEAR}"
    )

    assert dict(actual) == {p["id"]: p["source_group"] for p in EXPECTED["postings"]}


def test_deduplication_keeps_the_expected_postings(warehouse):
    actual = rows(
        warehouse,
        f"select id, year, source_group, repost_count from stg_postings where year<{PROBE_YEAR}",
    )

    assert {row[0]: row[1:] for row in actual} == {
        key: (p["year"], p["source_group"], p["repost_count"]) for key, p in KEPT.items()
    }


def test_totals_by_year(warehouse):
    actual = rows(
        warehouse,
        f"""select year, sum(repost_count), count(*) from stg_postings
        where year < {PROBE_YEAR} group by year""",
    )

    assert {str(year): (raw, kept) for year, raw, kept in actual} == {
        year: (c["raw"], c["deduplicated"]) for year, c in EXPECTED["totals"]["by_year"].items()
    }


def test_no_technology_posting_is_missing_from_the_candidates(warehouse):
    candidates = {row[0] for row in rows(warehouse, "select id from stg_tech_text")}

    assert {key for key, p in KEPT.items() if p["is_tech"]} <= candidates


def test_industry_flag_decides_technology_for_other_roles(warehouse):
    actual = dict(rows(warehouse, "select id, is_it_industry from stg_postings"))

    others = {key: p["is_tech"] for key, p in KEPT.items() if p["role"] == "Khác"}

    assert {key: actual[key] for key in others} == others


def test_title_hint_is_wide_but_respects_vietnamese_words(warehouse):
    actual = rows(
        warehouse,
        f"select job_title, has_data_ai_title_hint from stg_postings where year = {PROBE_YEAR}",
    )

    assert dict(actual) == {
        **dict.fromkeys(HINTED_TITLES, True),
        **dict.fromkeys(UNHINTED_TITLES, False),
    }


def test_missing_company_has_no_company_key(warehouse):
    query = f"select count(company_key) from stg_postings where year = {PROBE_YEAR}"

    assert rows(warehouse, query) == [(0,)]


def test_wrong_control_number_fails_the_build(work):
    wrong = control_counts()
    wrong["2022"] = {**wrong["2022"], "deduplicated": wrong["2022"]["deduplicated"] + 1}

    result = run_dbt("build", work, "wrong.duckdb", work / "raw", {"control_counts": wrong})

    assert result.returncode != 0
    assert "FAIL 1 assert_control_counts" in result.stdout, result.stdout


@pytest.mark.parametrize(("configured", "folder"), [(None, "data/raw"), ("some/raw", "some/raw")])
def test_relative_raw_folder_starts_at_the_project_root(work, configured, folder):
    raw_dir = None if configured is None else Path(configured)

    result = run_dbt("parse", work, "parse.duckdb", raw_dir)

    assert result.returncode == 0, result.stdout + result.stderr
    manifest = json.loads((work / "target" / "manifest.json").read_text(encoding="utf-8"))
    location = manifest["sources"]["source.vnjobs.raw.tinix"]["meta"]["external_location"]
    path = location.removeprefix("read_parquet('").removesuffix("')")
    assert Path(path).resolve() == config.PROJECT_ROOT / folder / "tinix.parquet"
