"""Build the whole warehouse on the fixture and check the marts against hand-made answers."""

import json
import math
import shutil
import statistics
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
import pytest
from fixtures.build import FIXTURE_DIR, write_fixtures

from vnjobs import VnjobsError, build, config

EXPECTED = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))
KEPT = {p["id"]: p for p in EXPECTED["postings"] if p["kept"]}
CONTROLS = {"control_counts": EXPECTED["totals"]["by_year"]}
RAW_ROWS = {
    row["id"]: row
    for row in map(
        json.loads, (FIXTURE_DIR / "tinix.jsonl").read_text(encoding="utf-8").splitlines()
    )
}

MARTS = (
    "fact_postings",
    "bridge_posting_skill",
    "bridge_posting_province",
    "dim_role",
    "dim_skill",
    "dim_province",
    "dim_year",
    "mart_trend",
    "mart_role_skill",
    "mart_salary",
)

# Inflation of ten percent a year makes the price index easy to compute by hand.
MADE_UP_CPI = [
    {"page": 1},
    [{"date": str(year), "value": 10.0} for year in (2025, 2024, 2023, 2022, 2021)],
]


def use_folders(monkeypatch, raw: Path, warehouse: Path, interim: Path) -> None:
    monkeypatch.setenv(config.RAW_ENV_VAR, str(raw))
    monkeypatch.setenv(config.WAREHOUSE_ENV_VAR, str(warehouse))
    monkeypatch.setenv(config.INTERIM_ENV_VAR, str(interim))


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("marts")
    write_fixtures(folder / "raw")
    (folder / "raw" / config.CPI_FILENAME).write_text(json.dumps(MADE_UP_CPI), encoding="utf-8")
    with pytest.MonkeyPatch.context() as monkeypatch:
        use_folders(monkeypatch, folder / "raw", folder / "x.duckdb", folder / "interim")
        config.WORK_DIR.mkdir(parents=True, exist_ok=True)
        build.run(CONTROLS)
    return folder


@pytest.fixture(scope="module")
def warehouse(built):
    with duckdb.connect(str(built / "x.duckdb"), read_only=True) as connection:
        yield connection


@pytest.fixture
def copy(built, tmp_path, monkeypatch) -> Path:
    """A private copy of the built folders, for tests that change something."""
    shutil.copytree(built / "raw", tmp_path / "raw")
    shutil.copytree(built / "interim" / "enrich", tmp_path / "interim" / "enrich")
    shutil.copy(built / "x.duckdb", tmp_path / "x.duckdb")
    use_folders(monkeypatch, tmp_path / "raw", tmp_path / "x.duckdb", tmp_path / "interim")
    return tmp_path


def build_marts(variables: dict | None = None) -> None:
    """Rebuild only the marts, on the folders the environment names."""
    selection = ["--select", *build.MARTS_SELECTION]
    build._run_dbt("marts", selection, CONTROLS | (variables or {}))


def rows(connection, query: str) -> list[tuple]:
    return connection.execute(query).fetchall()


def test_one_fact_row_per_deduplicated_posting(warehouse):
    actual = rows(warehouse, "select id, year, source_group, repost_count from fact_postings")

    assert {row[0]: row[1:] for row in actual} == {
        i: (p["year"], p["source_group"], p["repost_count"]) for i, p in KEPT.items()
    }


def test_scope_flags_match_the_answers(warehouse):
    actual = rows(warehouse, "select id, in_trend_scope, in_current_scope from fact_postings")

    assert {row[0]: row[1:] for row in actual} == {
        i: (p["in_trend_scope"], p["in_current_scope"]) for i, p in KEPT.items()
    }


def test_comparable_salary_is_readable_monthly_and_two_ended(warehouse):
    actual = dict(rows(warehouse, "select id, has_comparable_salary from fact_postings"))

    assert actual == {
        i: p["salary"]["status"] == "ok"
        and p["salary"]["period"] == "month"
        and not p["salary"]["is_one_sided"]
        for i, p in KEPT.items()
    }


def test_price_index_compounds_from_2022_and_stops_where_inflation_is_unknown(warehouse):
    actual = dict(rows(warehouse, "select year, price_index from dim_year"))

    assert actual[2026] is None
    assert {year: actual[year] for year in (2022, 2023, 2024, 2025)} == pytest.approx(
        {2022: 100.0, 2023: 110.0, 2024: 121.0, 2025: 133.1}
    )


def test_real_salary_divides_by_the_price_index(warehouse):
    query = """
        select id, year, monthly_salary_million_vnd, real_monthly_salary_million_vnd
        from fact_postings where has_comparable_salary
    """
    for posting_id, year, nominal, real in rows(warehouse, query):
        if year == 2026:
            assert real is None, posting_id
        else:
            assert real == pytest.approx(nominal / 1.1 ** (year - 2022)), posting_id


def test_data_ai_counts_of_the_trend_mart(warehouse):
    query = """
        select year, source_group, n from mart_trend
        where role = 'Data/AI' and source_group in ('all', 'A')
    """
    actual = {(year, group): n for year, group, n in rows(warehouse, query)}

    expected = {}
    for year, counts in EXPECTED["totals"]["data_ai_by_year"].items():
        expected[int(year), "all"] = counts["all_groups"]
        expected[int(year), "A"] = counts["group_a"]
    assert actual == expected


def test_only_group_a_up_to_2025_is_comparable_across_years(warehouse):
    query = "select distinct source_group, year from mart_trend where in_trend_scope"

    assert sorted(rows(warehouse, query)) == [("A", year) for year in (2022, 2023, 2024, 2025)]


@pytest.mark.parametrize(
    ("scope", "flag"), [("trend", "in_trend_scope"), ("current", "in_current_scope")]
)
def test_skill_share_counts_postings_with_requirements(warehouse, scope, flag):
    of_role = [
        p
        for i, p in KEPT.items()
        if p["role"] == "Data Analyst"
        and p[flag]
        and any(c.isalnum() for c in RAW_ROWS[i]["requirements"] or "")
    ]
    with_sql = sum("SQL" in p["skills"] for p in of_role)

    actual = rows(
        warehouse,
        f"""select n, n_postings, share, is_reportable from mart_role_skill
        where scope = '{scope}' and audience = 'all' and role = 'Data Analyst' and skill = 'SQL'""",
    )

    assert actual == [(with_sql, len(of_role), pytest.approx(with_sql / len(of_role)), False)]


def test_yearly_salary_median_uses_group_a_only(warehouse):
    amounts = [
        p["monthly_million_vnd"]
        for p in KEPT.values()
        if p["year"] == 2022 and p["in_trend_scope"]
        if p["monthly_million_vnd"] is not None
    ]

    [(n, median)] = rows(
        warehouse, "select n, median from mart_salary where breakdown = 'year' and year = 2022"
    )

    assert n == len(amounts)
    assert median == pytest.approx(statistics.median(amounts), abs=0.001)


def test_current_scope_salaries_are_nominal_and_data_ai_only(warehouse):
    query = "select n, real_median from mart_salary where scope = 'current' and breakdown = 'all'"
    expected = sum(
        p["role"] != "Khác"
        and p["in_current_scope"]
        and p["salary"]["status"] == "ok"
        and p["salary"]["period"] == "month"
        and not p["salary"]["is_one_sided"]
        for p in KEPT.values()
    )

    assert rows(warehouse, query) == [(expected, None)]


def test_province_weights_count_every_posting_once(warehouse):
    [(total,)] = rows(warehouse, "select sum(weight) from bridge_posting_province")

    assert math.isclose(total, len(KEPT))


def test_marts_hold_no_text_of_any_posting(warehouse):
    secrets = {
        value
        for row in RAW_ROWS.values()
        for column in ("job_title", "company_name", "location", "job_description", "requirements")
        if (value := (row[column] or "").strip())
    }
    # A title or address may legitimately equal a category, for example a province name.
    secrets -= {name for (name,) in rows(warehouse, "select province from dim_province")}

    for table in MARTS:
        columns = rows(warehouse, f"select column_name from (describe {table})")
        for (column,) in columns:
            values = rows(warehouse, f'select distinct cast("{column}" as varchar) from {table}')
            assert not secrets & {value for (value,) in values}, f"{table}.{column}"


def snapshot(warehouse_file: Path) -> dict[str, list]:
    with duckdb.connect(str(warehouse_file), read_only=True) as connection:
        return {table: rows(connection, f"select * from {table}") for table in MARTS}


def test_rebuilding_the_marts_gives_the_same_rows(copy):
    before = snapshot(copy / "x.duckdb")

    build.run(CONTROLS)

    assert snapshot(copy / "x.duckdb") == before


@pytest.mark.parametrize(
    ("industry", "position", "group", "level"),
    [
        (
            "Khách sạn - Nhà hàng - Du lịch",
            "Nhân Viên",
            "Khách sạn, nhà hàng và du lịch",
            "Nhân viên",
        ),
        ("Khác", "Chưa cập nhật", "Khác hoặc chưa xác định", "Không rõ"),
        (
            "IT Phần mềm / Marketing",
            "Thực Tập Sinh",
            "Công nghệ thông tin",
            "Thực tập hoặc mới đi làm",
        ),
        (
            "Kế toán / Kiểm toán",
            "Trưởng Nhóm / Giám Sát",
            "Tài chính, kế toán và ngân hàng",
            "Trưởng nhóm hoặc giám sát",
        ),
        (
            "Thương mại điện tử",
            "Quản lý / Trưởng phòng",
            "Kinh doanh và chăm sóc khách hàng",
            "Quản lý hoặc trưởng phòng",
        ),
        (
            "Kiến trúc - Thiết kế nội thất",
            "Phó Giám Đốc",
            "Xây dựng và bất động sản",
            "Giám đốc trở lên",
        ),
    ],
)
def test_industry_group_and_job_level(copy, industry, position, group, level):
    with duckdb.connect(str(copy / "x.duckdb")) as connection:
        connection.execute(
            "update stg_postings set job_industry = ?, job_position = ?", [industry, position]
        )

    build_marts()

    with duckdb.connect(str(copy / "x.duckdb"), read_only=True) as connection:
        query = "select distinct industry_group, job_level from fact_postings"
        assert rows(connection, query) == [(group, level)]


def test_wrong_control_number_fails_the_marts(copy):
    wrong = {year: dict(counts) for year, counts in CONTROLS["control_counts"].items()}
    wrong["2024"]["deduplicated"] += 1

    with pytest.raises(VnjobsError, match="assert_fact_control_counts"):
        build_marts({"control_counts": wrong})


def test_missing_inflation_file_fails_on_data_of_real_size(copy):
    (copy / "raw" / config.CPI_FILENAME).unlink()

    with pytest.raises(VnjobsError, match="assert_price_index_complete"):
        build_marts({"price_index_required_min_postings": 1})


def test_lost_province_share_fails_the_marts(copy):
    province_file = copy / "interim" / "enrich" / "posting_province.parquet"
    table = pq.read_table(province_file)
    pq.write_table(table.slice(1), province_file)

    with pytest.raises(VnjobsError, match="assert_province_weights_sum_to_one"):
        build_marts()
