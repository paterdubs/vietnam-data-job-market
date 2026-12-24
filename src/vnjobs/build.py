"""``vnjobs build``: dbt staging, then the Python enrichment, then the dbt marts.

dbt runs in its own process each time. A DuckDB file allows one writing process, and the dbt
adapter keeps the file open until its process ends, so running it in this process would keep
the warehouse locked, and its memory held, while the enrichment reads it.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Mapping

from vnjobs import VnjobsError, config, enrich

# The marts and the declaration of the Parquet tables they read. Staging runs without them
# because those files do not exist yet; with no such model dbt has nothing to do and succeeds.
MARTS_SELECTION = ("marts", "source:interim")

_FAILURE_LINE = re.compile(r"\b(?:ERROR|FAIL)\b|Error\b|Got \d+ results?")
_MAX_FAILURE_LINES = 8


def _require_dbt() -> None:
    try:
        found = importlib.util.find_spec("dbt.cli.main")
    except ModuleNotFoundError:
        found = None
    if found is None:
        raise VnjobsError(
            "dbt is not installed; run `uv sync`, which includes the dev dependency group"
        )


def _require_raw_file() -> None:
    raw_file = config.raw_dir() / config.POSTINGS_FILE.filename
    if not raw_file.is_file():
        raise VnjobsError(f"{raw_file} is missing, run `vnjobs ingest` first")


def _require_inflation_file() -> None:
    # The marts need it on data of real size; without this the build fails only at its end.
    cpi_file = config.raw_dir() / config.CPI_FILENAME
    if not cpi_file.is_file():
        raise VnjobsError(f"{cpi_file} is missing, run `vnjobs ingest` first")


def _dbt_command(selection: list[str], variables: Mapping | None) -> list[str]:
    project = str(config.DBT_DIR)
    command = [sys.executable, "-m", "dbt.cli.main", "--no-use-colors", "build"]
    command += ["--project-dir", project, "--profiles-dir", project, *selection]
    # Runs with their own interim folder must not share dbt's compiled files either.
    if os.environ.get(config.INTERIM_ENV_VAR, "").strip():
        command += ["--target-path", str(config.interim_dir() / "dbt_target")]
        command += ["--log-path", str(config.interim_dir() / "dbt_logs")]
    if variables is not None:
        command += ["--vars", json.dumps(variables)]
    return command


def _failure_summary(output: str) -> str:
    lines = [line.strip() for line in output.splitlines()]
    failed = [line for line in lines if _FAILURE_LINE.search(line)]
    return "; ".join((failed or [line for line in lines if line])[-_MAX_FAILURE_LINES:])


def _run_dbt(step: str, selection: list[str], variables: Mapping | None) -> None:
    environment = {
        **os.environ,
        config.INTERIM_ENV_VAR: str(config.interim_dir()),
        "PYTHONUTF8": "1",
    }
    started = time.perf_counter()
    completed = subprocess.run(
        _dbt_command(selection, variables),
        env=environment,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    output = completed.stdout + completed.stderr
    if completed.returncode != 0:
        print(output, file=sys.stderr)
        raise VnjobsError(f"dbt {step} failed: {_failure_summary(output)}")
    totals = [line.split("Done. ", 1)[1] for line in output.splitlines() if "Done. " in line]
    summary = totals[-1] if totals else "nothing to run"
    print(f"build: dbt {step}: {summary} in {time.perf_counter() - started:.1f} s", flush=True)


def run(dbt_variables: Mapping | None = None) -> None:
    """Build the warehouse. ``dbt_variables`` overrides project variables for other data."""
    _require_dbt()
    _require_raw_file()
    if dbt_variables is None:  # the project's own variables, so the real data
        _require_inflation_file()
    config.interim_dir().mkdir(parents=True, exist_ok=True)
    _run_dbt("staging", ["--exclude", *MARTS_SELECTION], dbt_variables)
    enrich.run()
    _run_dbt("marts", ["--select", *MARTS_SELECTION], dbt_variables)
