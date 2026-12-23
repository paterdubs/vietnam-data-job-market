"""Write the fixture rows in the same file formats and schemas as the raw datasets.

The rows are kept as JSON Lines so they stay readable in diffs and keep the difference
between a missing value (``null``) and an empty string.
"""

import csv
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

FIXTURE_DIR = Path(__file__).resolve().parent

POSTINGS_SCHEMA = pa.schema(
    [
        ("id", pa.int64()),
        ("job_title", pa.string()),
        ("company_name", pa.string()),
        ("salary", pa.string()),
        ("location", pa.string()),
        ("job_type", pa.string()),
        ("job_industry", pa.string()),
        ("experience_level", pa.string()),
        ("education_level", pa.string()),
        ("job_position", pa.string()),
        ("job_description", pa.string()),
        ("benefits", pa.string()),
        ("requirements", pa.string()),
        ("year", pa.int64()),
    ]
)

VIETJOBS_COLUMNS = (
    "job_title",
    "location",
    "country",
    "qualifications",
    "technical_skills",
    "soft_skills",
    "languages_required",
    "experience_required",
    "salary",
    "contract_type",
    "working_hours",
    "benefits",
    "description",
    "requirements_text",
    "category",
    "salary_min",
    "salary_max",
    "salary_avg",
)


def _read_rows(name: str, columns: tuple[str, ...]) -> list[dict]:
    path = FIXTURE_DIR / name
    with path.open(encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    for number, row in enumerate(rows, start=1):
        if set(row) != set(columns):
            raise ValueError(f"{name} row {number}: unexpected columns {sorted(row)}")
    return rows


def write_fixtures(destination: Path) -> tuple[Path, Path]:
    """Write ``tinix.parquet`` and ``VietJobs.csv`` into ``destination``.

    Returns the two paths in that order. Row order follows the source files.
    """
    destination.mkdir(parents=True, exist_ok=True)

    postings_path = destination / "tinix.parquet"
    postings = _read_rows("tinix.jsonl", tuple(POSTINGS_SCHEMA.names))
    pq.write_table(pa.Table.from_pylist(postings, schema=POSTINGS_SCHEMA), postings_path)

    vietjobs_path = destination / "VietJobs.csv"
    vietjobs = _read_rows("vietjobs.jsonl", VIETJOBS_COLUMNS)
    with vietjobs_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=VIETJOBS_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(vietjobs)

    return postings_path, vietjobs_path
