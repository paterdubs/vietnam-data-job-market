"""The pipeline from the fixture files to the checked warehouse, and rules broken on purpose.

Each broken rule is applied to a private copy and has to be named by ``check`` or by a dbt test.
"""

import shutil

import duckdb
import pyarrow.parquet as pq
import pytest

from vnjobs import VnjobsError, build, check, cli, config, enrich

# Known difference from the answers: the taxonomy does not know this wording of Data Modeling.
MISSED_SKILLS = {511: {"Data Modeling"}}


@pytest.fixture(scope="module")
def kept(expected) -> dict[int, dict]:
    return {p["id"]: p for p in expected["postings"] if p["kept"]}


@pytest.fixture(scope="module")
def warehouse(built_pipeline):
    with duckdb.connect(str(built_pipeline.warehouse), read_only=True) as connection:
        yield connection


def rows(connection, query: str) -> list[tuple]:
    return connection.execute(query).fetchall()


def execute(pipeline, *statements: str) -> None:
    """Change the warehouse of a copy, closing it again so that others can open it."""
    with duckdb.connect(str(pipeline.warehouse)) as connection:
        for statement in statements:
            connection.execute(statement)


def failed_checks(capsys, controls, summary: str = "checks failed") -> set[str]:
    """Run ``check``, which must fail, and return the names on its FAIL lines."""
    capsys.readouterr()
    with pytest.raises(VnjobsError, match=summary):
        check.run(controls)
    return {
        line.removeprefix("check: FAIL ").split(": expected ")[0]
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("check: FAIL ")
    }


# --- The result matches the hand-made answers --------------------------------


def test_every_check_passes_on_the_fixture(pipeline_copy, fixture_controls, capsys):
    capsys.readouterr()

    check.run(fixture_controls)

    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == f"check: {len(lines) - 1} checks passed"
    assert all(line.startswith("check: ok ") for line in lines[:-1])


def test_another_checksum_only_warns(pipeline_copy, fixture_controls, capsys):
    controls = check.Controls(
        **{**fixture_controls.__dict__, "checksums": {"tinix.parquet": "0" * 64}}
    )
    capsys.readouterr()

    check.run(controls)

    output = capsys.readouterr().out
    assert "check: warn SHA-256 of tinix.parquet" in output
    assert output.rstrip().endswith("checks passed, 1 of them with a warning")


def test_fact_postings_matches_the_answers(warehouse, kept):
    cursor = warehouse.execute("select * from fact_postings")
    names = [column[0] for column in cursor.description]
    actual = {row[0]: dict(zip(names, row, strict=True)) for row in cursor.fetchall()}

    assert set(actual) == set(kept)
    for key, answer in kept.items():
        row = actual[key]
        pay = answer["salary"]
        for column, value in {
            "year": answer["year"],
            "source_group": answer["source_group"],
            "repost_count": answer["repost_count"],
            "role": answer["role"],
            "salary_status": pay["status"],
            "salary_min": pay["min"],
            "salary_max": pay["max"],
            "salary_currency": pay["currency"],
            "salary_period": pay["period"],
            "is_one_sided": pay["is_one_sided"],
            "experience_min": answer["experience"]["min"],
            "experience_max": answer["experience"]["max"],
            "is_entry_level": answer["is_entry_level"],
            "is_tech": answer["is_tech"],
            "in_trend_scope": answer["in_trend_scope"],
            "in_current_scope": answer["in_current_scope"],
        }.items():
            assert row[column] == value, (key, column)
        amount = answer["monthly_million_vnd"]
        assert row["monthly_salary_million_vnd"] == (
            None if amount is None else pytest.approx(amount, abs=0.001)
        ), key


def test_province_bridge_matches_the_answers(warehouse, kept):
    actual: dict[int, list] = {}
    query = "select id, province, weight, old_provinces from bridge_posting_province"
    for key, province, weight, old in rows(warehouse, query):
        actual.setdefault(key, []).append((province, round(weight, 6), sorted(old)))

    assert {key: sorted(shares) for key, shares in actual.items()} == {
        key: sorted(
            (s["province"], s["weight"], sorted(s["old_provinces"])) for s in p["provinces"]
        )
        for key, p in kept.items()
    }


def test_skill_bridge_matches_the_answers(warehouse, kept):
    actual: dict[int, set] = {key: set() for key in kept}
    for key, skill in rows(warehouse, "select id, skill from bridge_posting_skill"):
        actual[key].add(skill)

    assert actual == {
        key: set(p["skills"]) - MISSED_SKILLS.get(key, set()) for key, p in kept.items()
    }


def test_totals_by_year_match_the_answers(warehouse, expected):
    query = """
        select year, sum(repost_count), count(*) from fact_postings group by year
    """
    actual = {str(year): (raw, n) for year, raw, n in rows(warehouse, query)}

    assert actual == {
        year: (c["raw"], c["deduplicated"]) for year, c in expected["totals"]["by_year"].items()
    }
    [(trend, current)] = rows(
        warehouse,
        """select count(*) filter (where in_trend_scope),
        count(*) filter (where in_current_scope) from fact_postings""",
    )
    assert (trend, current) == (
        expected["totals"]["in_trend_scope"],
        expected["totals"]["in_current_scope"],
    )


def test_salary_status_by_group_matches_the_answers(warehouse, expected):
    query = "select source_group, salary_status, count(*) from fact_postings group by all"
    actual = {(group, status): n for group, status, n in rows(warehouse, query)}

    assert actual == {
        (group, status): n
        for group, statuses in expected["totals"]["salary_status_by_group"].items()
        for status, n in statuses.items()
        if n
    }


# --- Data broken after the build ---------------------------------------------


def test_a_repost_that_survived_deduplication(pipeline_copy, fixture_controls, capsys):
    columns = "* replace (205 as id, 1 as repost_count)"
    execute(
        pipeline_copy,
        f"insert into stg_postings select {columns} from stg_postings where id = 201",
        f"insert into fact_postings select {columns} from fact_postings where id = 201",
    )

    assert {
        "postings 2022",
        "postings total",
        "raw postings behind fact_postings",
        "ids differing between the enrichment Parquet and fact_postings",
    } <= failed_checks(capsys, fixture_controls)


def test_a_posting_moved_to_another_source_group(pipeline_copy, fixture_controls, capsys):
    execute(pipeline_copy, "update stg_posting_keys set source_group = 'B' where id = 201")

    assert failed_checks(capsys, fixture_controls) == {
        "postings 2022",
        "postings total",
        "fact_postings year, source group or reposts unlike staging",
    }


def test_a_wrong_scope_flag(pipeline_copy, fixture_controls, capsys):
    execute(pipeline_copy, "update fact_postings set in_trend_scope = false where id = 201")

    assert failed_checks(capsys, fixture_controls) == {
        "in_trend_scope rows breaking its definition"
    }


def test_a_wrong_province_weight(pipeline_copy, fixture_controls, capsys):
    execute(pipeline_copy, "update bridge_posting_province set weight = 0.5 where id = 201")

    assert failed_checks(capsys, fixture_controls) == {
        "postings whose province weights do not add up to 1",
        "bridge_posting_province rows unlike posting_province.parquet",
    }


@pytest.mark.parametrize(
    ("table", "failure"),
    [
        (enrich.POSTING_TABLE, "ids differing between the enrichment Parquet and fact_postings"),
        (enrich.SKILL_TABLE, "bridge_posting_skill rows unlike posting_skill.parquet"),
    ],
)
def test_parquet_from_another_run(pipeline_copy, fixture_controls, capsys, table, failure):
    path = enrich.output_dir() / f"{table}.parquet"
    pq.write_table(pq.read_table(path).slice(1), path)

    assert failure in failed_checks(capsys, fixture_controls)


@pytest.mark.parametrize("column", ["company_name", "employer"])
def test_a_column_added_to_a_mart(pipeline_copy, fixture_controls, capsys, column):
    execute(pipeline_copy, f"alter table fact_postings add column {column} varchar")

    failed = failed_checks(capsys, fixture_controls)

    assert "mart columns unlike the dbt project" in failed
    assert ("text or company columns" in failed) == (column == "company_name")


def test_a_company_name_where_the_hash_belongs(pipeline_copy, fixture_controls, capsys):
    execute(pipeline_copy, "update fact_postings set company_key = 'Made Up Co' where id = 201")

    capsys.readouterr()

    with pytest.raises(VnjobsError, match="company_key values that are not hashes") as error:
        check.run(fixture_controls)

    assert "Made Up Co" not in capsys.readouterr().out + str(error.value)


def test_a_summary_table_from_another_build(pipeline_copy, fixture_controls, capsys):
    execute(pipeline_copy, "delete from mart_trend where year = 2022")

    assert failed_checks(capsys, fixture_controls) == {"mart_trend total unlike fact_postings"}


# --- Rules broken in the code or the SQL -------------------------------------


@pytest.mark.parametrize(
    ("target", "name", "value", "failure"),
    [
        (config, "USD_TO_VND", 25_000, "salaries unlike the current parser"),
        (
            check.experience,
            "parse_experience",
            lambda value: check.experience.ExperienceResult(check.experience.Status.OK, 0, 0),
            "experience values unlike the current parser",
        ),
        (
            check.classify,
            "classify_title",
            lambda title: check.classify.RoleResult("BI", "made_up", ("BI",)),
            "roles unlike the current rules",
        ),
    ],
)
def test_code_changed_after_the_build(
    pipeline_copy, fixture_controls, monkeypatch, capsys, target, name, value, failure
):
    monkeypatch.setattr(target, name, value)

    assert failed_checks(capsys, fixture_controls) == {failure}


def broken_dbt_project(tmp_path, monkeypatch, model: str, rule: str, broken: str) -> None:
    project = tmp_path / "dbt"
    shutil.copytree(config.DBT_DIR, project, ignore=shutil.ignore_patterns("target", "logs"))
    path = project / "models" / model
    sql = path.read_text(encoding="utf-8")
    assert rule in sql
    path.write_text(sql.replace(rule, broken), encoding="utf-8")
    monkeypatch.setattr(config, "DBT_DIR", project)


def test_deduplication_removed_from_the_sql(pipeline_copy, tmp_path, monkeypatch, dbt_variables):
    broken_dbt_project(
        tmp_path,
        monkeypatch,
        "staging/stg_postings.sql",
        "group by year, company_hash, title_hash, content_md5",
        "group by id, year, company_hash, title_hash, content_md5",
    )

    with pytest.raises(VnjobsError, match="assert_no_reposts_remain"):
        build.run(dbt_variables)


def test_trend_scope_widened_in_the_sql(pipeline_copy, tmp_path, monkeypatch, dbt_variables):
    broken_dbt_project(
        tmp_path,
        monkeypatch,
        "marts/fact_postings.sql",
        "source_group = 'A' and year between 2022 and 2025 as in_trend_scope",
        "source_group = 'A' and year between 2022 and 2026 as in_trend_scope",
    )

    with pytest.raises(VnjobsError, match="assert_flags_consistent"):
        build._run_dbt("marts", ["--select", *build.MARTS_SELECTION], dbt_variables)


# --- What the command says when it cannot check ------------------------------


def test_fixture_against_the_real_numbers_fails_and_warns_of_the_checksum(pipeline_copy, capsys):
    assert cli.main(["check"]) == 1

    captured = capsys.readouterr()
    assert "check: warn SHA-256 of tinix.parquet" in captured.out
    assert "check: FAIL postings 2022" in captured.out
    assert "check: ok   roles unlike the current rules" in captured.out  # nothing stopped early
    assert captured.err.startswith("vnjobs check: error: ")
    assert "Traceback" not in captured.err


def test_no_warehouse(pipeline_copy, capsys):
    pipeline_copy.warehouse.unlink()

    assert cli.main(["check"]) == 1
    assert "run `vnjobs build`" in capsys.readouterr().err
    assert not pipeline_copy.warehouse.exists()


def test_file_that_is_no_warehouse(pipeline_copy, fixture_controls):
    pipeline_copy.warehouse.write_bytes(b"not a database" * 1000)

    with pytest.raises(VnjobsError, match="cannot open"):
        check.run(fixture_controls)


def test_missing_table(pipeline_copy, fixture_controls, capsys):
    execute(pipeline_copy, "drop table mart_salary")

    failed = failed_checks(capsys, fixture_controls, "lacks the tables mart_salary")

    assert "required tables missing" in failed


def test_missing_source_files(pipeline_copy, fixture_controls, capsys):
    shutil.rmtree(pipeline_copy.folder / "raw")
    controls = check.Controls(
        **{**fixture_controls.__dict__, "checksums": {"tinix.parquet": "0" * 64}}
    )

    assert failed_checks(capsys, controls) == {
        "SHA-256 of tinix.parquet",
        "vietjobs could not run",
        "raw years could not run",
    }


def test_build_on_real_data_needs_the_inflation_file_first(pipeline_copy, monkeypatch):
    (pipeline_copy.folder / "raw" / config.CPI_FILENAME).unlink()
    monkeypatch.setattr(build, "_run_dbt", lambda *args: pytest.fail("dbt ran"))

    with pytest.raises(VnjobsError, match="run `vnjobs ingest`"):
        build.run()
