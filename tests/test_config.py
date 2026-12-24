import dataclasses
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from vnjobs import config


def test_default_warehouse_is_used_when_variable_is_unset_or_blank(monkeypatch):
    monkeypatch.delenv("VNJOBS_DB", raising=False)
    assert config.warehouse_path() == config.PROJECT_ROOT / "data" / "warehouse.duckdb"

    monkeypatch.setenv("VNJOBS_DB", "  ")
    assert config.warehouse_path() == config.DEFAULT_WAREHOUSE


def test_relative_warehouse_path_is_anchored_at_the_project_root(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VNJOBS_DB", "data/work/x.duckdb")

    assert config.warehouse_path() == config.PROJECT_ROOT / "data" / "work" / "x.duckdb"


def test_absolute_warehouse_path_is_kept(monkeypatch, tmp_path):
    monkeypatch.setenv("VNJOBS_DB", str(tmp_path / "x.duckdb"))

    assert config.warehouse_path() == tmp_path / "x.duckdb"


@pytest.mark.parametrize(
    ("variable", "resolve", "default"),
    [
        ("VNJOBS_RAW_DIR", config.raw_dir, config.RAW_DIR),
        ("VNJOBS_INTERIM_DIR", config.interim_dir, config.INTERIM_DIR),
    ],
)
def test_data_folders_can_be_moved(variable, resolve, default, monkeypatch, tmp_path):
    monkeypatch.delenv(variable, raising=False)
    assert resolve() == default

    monkeypatch.setenv(variable, "data/work/other")
    assert resolve() == config.PROJECT_ROOT / "data" / "work" / "other"

    monkeypatch.setenv(variable, str(tmp_path))
    assert resolve() == tmp_path


def test_project_root_holds_the_project_file():
    assert (config.PROJECT_ROOT / "pyproject.toml").is_file()


def test_yearly_controls_add_up_to_the_totals():
    years = config.POSTINGS_BY_YEAR.values()

    assert list(config.POSTINGS_BY_YEAR) == [2022, 2023, 2024, 2025, 2026]
    assert sum(year.raw for year in years) == config.POSTINGS_FILE.rows == 606_878
    assert sum(year.deduplicated for year in years) == 554_663
    assert sum(year.group_a for year in years) == 541_677
    assert sum(year.group_b for year in years) == 39_944
    assert sum(year.group_c for year in years) == 25_257


@pytest.mark.parametrize("year", config.POSTINGS_BY_YEAR)
def test_source_groups_partition_each_year(year):
    control = config.POSTINGS_BY_YEAR[year]

    assert control.group_a + control.group_b + control.group_c == control.raw
    assert 0 < control.deduplicated <= control.raw


@pytest.mark.parametrize("source", [config.POSTINGS_FILE, config.VIETJOBS_FILE])
def test_source_files_carry_full_sha256(source):
    assert re.fullmatch(r"[0-9a-f]{64}", source.sha256)


def test_control_numbers_cannot_be_modified():
    with pytest.raises(TypeError):
        config.POSTINGS_BY_YEAR[2022] = config.POSTINGS_BY_YEAR[2023]
    with pytest.raises(dataclasses.FrozenInstanceError):
        config.POSTINGS_BY_YEAR[2022].raw = 0


# Runs dbt for real, in its own process, to read what DuckDB actually applied.
SETTINGS_QUERY = """
select
    current_setting('memory_limit') as memory_limit,
    current_setting('threads') as threads,
    current_setting('temp_directory') as temp_directory,
    (select path from duckdb_databases() where database_name = current_database()) as path
"""


def query_through_dbt(cwd: Path, dbt_dir: str, warehouse: str, scratch: Path) -> dict:
    completed = subprocess.run(
        [
            sys.executable, "-m", "dbt.cli.main", "show",
            "--inline", SETTINGS_QUERY, "--output", "json", "--quiet",
            "--project-dir", dbt_dir, "--profiles-dir", dbt_dir,
            "--target-path", str(scratch / "target"), "--log-path", str(scratch / "logs"),
        ],
        cwd=cwd,
        env={**os.environ, "VNJOBS_DB": warehouse},
        capture_output=True,
        encoding="utf-8",
    )  # fmt: skip
    assert completed.returncode == 0, completed.stdout + completed.stderr
    return json.loads(completed.stdout)["show"][0]


# (working directory, value passed as project and profiles directory); None means outside the
# project, which exposes any resolution relative to the working directory.
INVOCATIONS = {
    "from_root": (config.PROJECT_ROOT, "dbt"),
    "from_dbt_dir": (config.DBT_DIR, "."),
    "from_outside": (None, str(config.DBT_DIR)),
}


# An absolute path does not depend on the working directory, so one invocation covers it.
@pytest.mark.parametrize(
    ("kind", "invocation"),
    [*(("relative", name) for name in INVOCATIONS), ("absolute", "from_outside")],
)
def test_dbt_opens_the_same_warehouse_with_limits_applied(kind, invocation, monkeypatch, tmp_path):
    name = f"test_{uuid.uuid4().hex}.duckdb"
    warehouse = f"data/work/{name}" if kind == "relative" else str(tmp_path / name)
    monkeypatch.setenv("VNJOBS_DB", warehouse)
    expected = config.warehouse_path()
    config.WORK_DIR.mkdir(parents=True, exist_ok=True)
    cwd, dbt_dir = INVOCATIONS[invocation]

    try:
        cwd = cwd or tmp_path
        row = query_through_dbt(cwd, dbt_dir, warehouse, tmp_path)

        assert Path(row["path"]).resolve() == expected.resolve()
        assert row["memory_limit"] == "1.8 GiB"  # DuckDB's rendering of 2GB
        assert int(row["threads"]) == config.DUCKDB_THREADS
        # DuckDB reports this one as configured, so anchor it where dbt ran.
        assert (cwd / row["temp_directory"]).resolve() == config.WORK_DIR / "duckdb_tmp"
    finally:
        expected.unlink(missing_ok=True)
