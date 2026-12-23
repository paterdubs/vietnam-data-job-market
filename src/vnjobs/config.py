"""Project paths, DuckDB limits and the control numbers of the source datasets."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
WORK_DIR = DATA_DIR / "work"
PUBLISHED_DIR = DATA_DIR / "published"
RESULTS_DIR = PROJECT_ROOT / "reports" / "results"
DBT_DIR = PROJECT_ROOT / "dbt"

WAREHOUSE_ENV_VAR = "VNJOBS_DB"
DEFAULT_WAREHOUSE = DATA_DIR / "warehouse.duckdb"

# dbt/profiles.yml repeats these values and the default warehouse path.
DUCKDB_MEMORY_LIMIT = "2GB"
DUCKDB_THREADS = 4

DOWNLOAD_USER_AGENT = "vnjobs/0.1"
DOWNLOAD_TIMEOUT_SECONDS = 60.0  # per socket operation, not for the whole file
DOWNLOAD_ATTEMPTS = 4
DOWNLOAD_BACKOFF_SECONDS = 2.0  # doubles after every failed attempt
DOWNLOAD_CHUNK_BYTES = 1024 * 1024


def warehouse_path() -> Path:
    """Return the DuckDB file named by ``VNJOBS_DB``, relative paths anchored at the root."""
    configured = os.environ.get(WAREHOUSE_ENV_VAR, "").strip()
    if not configured:
        return DEFAULT_WAREHOUSE
    return PROJECT_ROOT / configured


def ensure_work_dirs() -> None:
    """Create the folders DuckDB writes to; it does not create missing parents itself."""
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    warehouse_path().parent.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class SourceFile:
    filename: str
    sha256: str
    rows: int
    url: str


def _hugging_face_url(repository: str, revision: str, filename: str) -> str:
    return f"https://huggingface.co/datasets/{repository}/resolve/{revision}/{filename}"


@dataclass(frozen=True)
class YearControl:
    """Expected row counts for one year; the source groups partition the raw rows."""

    raw: int
    deduplicated: int
    group_a: int
    group_b: int
    group_c: int


POSTINGS_FILE = SourceFile(
    filename="tinix.parquet",
    sha256="4d5e11b58490edc40900386986de71e844cd9f0f3a5fc714418747f66462f834",
    rows=606_878,
    # A commit rather than "main", so that the bytes behind the URL cannot change.
    url=_hugging_face_url(
        "tinixai/vietnamese-job-descriptions",
        "679c3a17347ff6ce769d9bf510c122a087493cf6",
        "data.parquet",
    ),
)
VIETJOBS_FILE = SourceFile(
    filename="VietJobs.csv",
    sha256="85862b06fda4e814fe0c1d8622f173d189c92758345f77df16d1232d0c49d477",
    rows=48_092,
    url=_hugging_face_url(
        "dinhieufam/VietJobs", "ea140511b77935704e93d21c2973b72f46d48902", "VietJobs.csv"
    ),
)
# Rows repeating an earlier (job_title, description, requirements_text).
VIETJOBS_DUPLICATE_ROWS = 10_677

# World Bank revises this series, so it is checked by structure instead of by SHA-256.
CPI_FILENAME = "cpi_vnm.json"
CPI_COUNTRY = "VNM"
CPI_INDICATOR = "FP.CPI.TOTL.ZG"
CPI_URL = (
    f"https://api.worldbank.org/v2/country/{CPI_COUNTRY}/indicator/{CPI_INDICATOR}"
    "?format=json&date=2021:2025"
)
CPI_REQUIRED_YEARS = (2022, 2023, 2024, 2025)

POSTINGS_BY_YEAR: Mapping[int, YearControl] = MappingProxyType(
    {
        2022: YearControl(111_033, 103_948, 90_362, 20_338, 333),
        2023: YearControl(129_674, 117_337, 129_138, 483, 53),
        2024: YearControl(159_049, 141_722, 158_930, 104, 15),
        2025: YearControl(160_386, 145_278, 157_010, 90, 3_286),
        2026: YearControl(46_736, 46_378, 6_237, 18_929, 21_570),
    }
)
