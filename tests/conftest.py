"""The whole pipeline built once on the fixture, shared by the tests that only need its result."""

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest
from fixtures.build import FIXTURE_DIR, write_fixtures

from vnjobs import build, check, config

# Inflation of ten percent a year, made up.
MADE_UP_CPI = [
    {"page": 1},
    [{"date": str(year), "value": 10.0} for year in (2025, 2024, 2023, 2022, 2021)],
]


@dataclass(frozen=True)
class Pipeline:
    folder: Path

    @property
    def warehouse(self) -> Path:
        return self.folder / "x.duckdb"

    def use(self, monkeypatch) -> None:
        """Point every step at the folders of this build."""
        monkeypatch.setenv(config.RAW_ENV_VAR, str(self.folder / "raw"))
        monkeypatch.setenv(config.WAREHOUSE_ENV_VAR, str(self.warehouse))
        monkeypatch.setenv(config.INTERIM_ENV_VAR, str(self.folder / "interim"))


@pytest.fixture(scope="session")
def expected() -> dict:
    return json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def fixture_controls(expected) -> check.Controls:
    """The control numbers of the fixture; its files have no pinned checksum."""
    return check.Controls(
        by_year={
            int(year): config.YearControl(**counts)
            for year, counts in expected["totals"]["by_year"].items()
        },
        vietjobs_rows=expected["vietjobs"]["rows"],
        vietjobs_duplicate_rows=expected["vietjobs"]["duplicate_rows"],
        checksums={},
    )


@pytest.fixture(scope="session")
def dbt_variables(expected) -> dict:
    return {"control_counts": expected["totals"]["by_year"]}


@pytest.fixture(scope="session")
def built_pipeline(tmp_path_factory, dbt_variables) -> Pipeline:
    """Read-only for tests; take ``pipeline_copy`` to change anything."""
    pipeline = Pipeline(tmp_path_factory.mktemp("pipeline"))
    write_fixtures(pipeline.folder / "raw")
    cpi_file = pipeline.folder / "raw" / config.CPI_FILENAME
    cpi_file.write_text(json.dumps(MADE_UP_CPI), encoding="utf-8")
    with pytest.MonkeyPatch.context() as monkeypatch:
        pipeline.use(monkeypatch)
        config.ensure_work_dirs()
        build.run(dbt_variables)
    return pipeline


@pytest.fixture
def pipeline_copy(built_pipeline, tmp_path, monkeypatch) -> Pipeline:
    """A private copy of the built folders, already selected by the environment."""
    source, copy = built_pipeline.folder, Pipeline(tmp_path)
    shutil.copytree(source / "raw", tmp_path / "raw")
    shutil.copytree(source / "interim" / "enrich", tmp_path / "interim" / "enrich")
    shutil.copy(built_pipeline.warehouse, copy.warehouse)
    copy.use(monkeypatch)
    return copy
