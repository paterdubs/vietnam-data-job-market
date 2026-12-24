"""``vnjobs export``: write ``data/published/``, the only data the web app reads.

The folder holds copies of rows and columns of ``reports/results/`` (values are copied as text,
never recomputed or re-rounded), one anonymous table of skills per Data/AI posting for the
roadmap, and the web form salary model. It is built beside the old folder, checked, and only then
swapped in. ``tables`` lists what is published, ``documents`` writes the manifest and the texts,
and ``checks`` keeps posting text, company names and contact details out of the folder.
"""

import json
import os
import random
import shutil
import tempfile
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from vnjobs import VnjobsError, config
from vnjobs.export import checks, documents, tables
from vnjobs.salary_model import predict, train

SHUFFLE_SEED = 20261224

_POSTINGS_QUERY = """
select
    f.role,
    f.is_entry_level,
    coalesce(list(b.skill order by b.skill) filter (where b.skill is not null), []) as skills
from fact_postings as f
left join bridge_posting_skill as b using (id)
where f.is_data_ai and f.in_current_scope
group by f.id, f.role, f.is_entry_level
"""


_ANALYSIS_SCRIPTS = {
    "a_a1": "a_source_shift",
    "a_a2": "a_source_shift",
    "a_a3": "a_leave_one_out",
    "b_b1": "b_salary",
    "b_b2": "b_salary",
    "b_b3": "b_entry",
    "b_b4": "b_provinces",
    "c_structure": "c_structure",
    "c_skills": "c_skills",
    "c_pairs": "c_pairs",
    "c_salary": "c_salary",
    "c_entry": "c_entry",
    "c5_": "c5_skill_premium",
    "roadmap_": "roadmap_sensitivity",
}


def _result_path(results_dir: Path, name: str) -> Path:
    path = results_dir / name
    if path.is_file():
        return path
    command = "git checkout -- reports/results"
    if name.startswith("model_"):
        command = "uv run vnjobs train"
    for prefix, script in _ANALYSIS_SCRIPTS.items():
        if name.startswith(prefix):
            command = f"uv run python -m analysis.{script}"
    raise VnjobsError(f"{path} is missing, run `{command}`")


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_csv(path: Path, table: pd.DataFrame) -> None:
    table.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")


def select_rows(table: tables.Table, results_dir: Path) -> pd.DataFrame:
    """The published rows and columns of one result file."""
    source = checks.read_csv(_result_path(results_dir, table.source))
    wanted = [*table.kinds, *(column for column, _ in table.keep)]
    missing = sorted(set(wanted) - set(source.columns))
    if missing:
        raise VnjobsError(f"{table.source} lacks the columns {missing}; rerun its analysis")
    for column, values in table.keep:
        source = source[source[column].isin(values)]
    if source.empty:
        raise VnjobsError(f"{table.source} has no row for {table.name}; rerun its analysis")
    return source[list(table.kinds)].reset_index(drop=True)


def _write_document(path: Path, document: tables.Document, results_dir: Path) -> None:
    source = json.loads(_result_path(results_dir, document.source).read_text(encoding="utf-8"))
    missing = sorted(set(document.keys) - set(source))
    if missing:
        raise VnjobsError(f"{document.source} lacks the keys {missing}; rerun its analysis")
    content = {key: source[key] for key in document.keys}
    _write_text(path, json.dumps(content, ensure_ascii=False, indent=2) + "\n")


def _read_warehouse(warehouse: Path) -> tuple[pa.Table, pd.DataFrame]:
    """The roadmap postings, numbered in a shuffled order, and the skill catalog."""
    if not warehouse.is_file():
        raise VnjobsError(f"{warehouse} is missing, run `vnjobs build` to create it")
    limits = {
        "memory_limit": config.DUCKDB_MEMORY_LIMIT,
        "threads": config.DUCKDB_THREADS,
        "temp_directory": str(config.WORK_DIR / "duckdb_tmp"),
    }
    try:
        with duckdb.connect(str(warehouse), read_only=True, config=limits) as connection:
            rows = connection.execute(_POSTINGS_QUERY).fetchall()
            catalog = connection.execute(
                "select skill, skill_group, is_generic from dim_skill order by skill"
            ).df()
    except duckdb.Error as error:
        raise VnjobsError(
            f"cannot read {warehouse}, close other programs using it or run `vnjobs build`: {error}"
        ) from error
    if not rows:
        raise VnjobsError(f"{warehouse} has no Data/AI posting of 2025-2026, run `vnjobs build`")
    # Sorting by content first removes every trace of the warehouse order, ids included.
    ordered = sorted((role, bool(entry), tuple(skills)) for role, entry, skills in rows)
    random.Random(SHUFFLE_SEED).shuffle(ordered)
    roles, entry, skills = zip(*ordered, strict=True)
    postings = pa.table(
        [range(1, len(ordered) + 1), roles, entry, [list(names) for names in skills]],
        schema=tables.POSTINGS_SCHEMA,
    )
    return postings, catalog


def _build(folder: Path, warehouse: Path, results_dir: Path, model_dir: Path) -> None:
    postings, catalog = _read_warehouse(warehouse)
    predict.load_model(model_dir)  # fails with the command to run before anything is written
    for table in tables.TABLES:
        _write_csv(folder / table.name, select_rows(table, results_dir))
    for document in tables.DOCUMENTS:
        _write_document(folder / document.name, document, results_dir)
    pq.write_table(postings, folder / tables.POSTINGS_FILE, compression="zstd")
    _write_csv(folder / tables.CATALOG_FILE, catalog)
    for name in tables.MODEL_FILES:
        shutil.copyfile(model_dir / name, folder / name)
    manifest = documents.manifest_of(folder)
    _write_text(
        folder / tables.MANIFEST_FILE, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )
    _write_text(folder / tables.README_FILE, documents.readme(manifest))
    _write_text(folder / tables.LICENSE_FILE, documents.LICENSE_TEXT)


def _replace_folder(new: Path, target: Path, retired: Path) -> None:
    """Swap ``new`` into ``target``; on failure the previous folder stays in place."""
    shutil.rmtree(retired, ignore_errors=True)
    if target.exists():
        os.replace(target, retired)
    try:
        os.replace(new, target)
    except OSError:
        if retired.exists():
            os.replace(retired, target)
        raise
    shutil.rmtree(retired, ignore_errors=True)


def run(
    out_dir: Path | None = None,
    results_dir: Path | None = None,
    model_dir: Path | None = None,
    warehouse: Path | None = None,
) -> None:
    """Replace the published folder with one built from the warehouse, results and model."""
    target = (out_dir or config.PUBLISHED_DIR).resolve()
    retired = target.with_name(f".{target.name}-old")
    try:
        if retired.exists() and not target.exists():  # a run was killed between two renames
            os.replace(retired, target)
        if (
            target.exists()
            and any(target.iterdir())
            and not (target / tables.MANIFEST_FILE).is_file()
        ):
            raise VnjobsError(f"{target} holds other files; it will not be replaced")
        target.parent.mkdir(parents=True, exist_ok=True)
        config.WORK_DIR.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(dir=target.parent, prefix=f".{target.name}-new-"))
        try:
            _build(
                folder,
                warehouse or config.warehouse_path(),
                results_dir or config.RESULTS_DIR,
                model_dir or train.default_model_dir(),
            )
            checks.check_published(folder)
            size = sum(path.stat().st_size for path in folder.iterdir())
            _replace_folder(folder, target, retired)
        finally:  # also runs on Ctrl+C; a published folder is no longer at this path
            shutil.rmtree(folder, ignore_errors=True)
    except (OSError, pa.ArrowException) as error:
        raise VnjobsError(f"export failed, {target} was not replaced: {error}") from error
    print(f"export: {len(tables.published_files())} files, {size / 1e6:.2f} MB in {target}")
