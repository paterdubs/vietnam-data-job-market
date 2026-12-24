"""The published folder: what it holds, what it must never hold, and how it is replaced."""

import json
import os
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest

from vnjobs import VnjobsError, cli, config, export, roadmap
from vnjobs.salary_model import models, predict, settings, train

sys.path.insert(0, str(config.PROJECT_ROOT))

from analysis import roadmap_sensitivity  # noqa: E402

ROLES = ("Data Analyst", "Data Engineer", "Khác")
BANDS = ("1 năm", "3-4 năm")
PROVINCES = ("Hà Nội", "TP. Hồ Chí Minh")
SKILLS = ("Excel", "Python", "SQL")
TITLE = "Chuyên viên bí mật của Công ty Giả Lập Tím"
COMPANY_HASH = "0123456789abcdef0123456789abcdef"


def made_up_rows(count: int = 120) -> pd.DataFrame:
    rng = np.random.default_rng(1)
    return pd.DataFrame(
        {
            "year": rng.choice((2025, 2026), count),
            "role": rng.choice(ROLES, count),
            "is_tech": True,
            "experience_band": rng.choice(BANDS, count),
            "title": np.where(np.arange(count) % 2, TITLE, f"{TITLE} làm từ xa"),
            "company_key": COMPANY_HASH,
            "provinces": [((str(rng.choice(PROVINCES)), 1.0),) for _ in range(count)],
            "skills": [(str(rng.choice(SKILLS)),) for _ in range(count)],
            "salary": rng.uniform(8, 40, count),
        }
    )


def made_up_model(detailed: bool = False) -> predict.SalaryModel:
    rows = made_up_rows().assign(industry_group="Công nghệ thông tin", job_level="Nhân viên")
    quick = (("max_leaf_nodes", 7), ("learning_rate", 0.1), ("max_iter", 10))
    spec = models.Spec("boosting", (*quick, ("min_samples_leaf", 10)), detailed=detailed)
    fitted = models.fit(spec, rows, models.Years({2025: 100.0}, 2026))
    return predict.SalaryModel(
        fitted=fitted,
        offsets=(0.0, 0.0),
        roles=ROLES,
        provinces=PROVINCES,
        skills=SKILLS,
        similar=predict.similar_counts(rows),
    )


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("model")
    train._save_model(folder, made_up_model())
    return folder


@pytest.fixture(scope="module")
def sources(built_pipeline, model_dir) -> dict:
    return {
        "warehouse": built_pipeline.warehouse,
        "results_dir": config.RESULTS_DIR,
        "model_dir": model_dir,
    }


@pytest.fixture(scope="module")
def exported(sources, tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("export") / "published"
    export.run(out_dir=folder, **sources)
    return folder


@pytest.fixture
def previous(exported, tmp_path) -> Path:
    """A published folder that a failing export must leave as it is."""
    folder = tmp_path / "published"
    shutil.copytree(exported, folder)
    (folder / export.tables.LICENSE_FILE).write_text("old", encoding="utf-8")
    return folder


@pytest.fixture
def results(tmp_path) -> Path:
    folder = tmp_path / "results"
    shutil.copytree(config.RESULTS_DIR, folder)
    return folder


def contents(folder: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in folder.iterdir()}


def assert_blocked(previous: Path, sources: dict, message: str) -> None:
    before = contents(previous)
    with pytest.raises(VnjobsError, match=message):
        export.run(out_dir=previous, **sources)
    assert contents(previous) == before
    assert [p.name for p in previous.parent.iterdir() if p.name.startswith(".")] == []


def change_cell(path: Path, column: str, value: str) -> None:
    """Put ``value`` in the last row, which belongs to no filtered-out scenario if possible."""
    table = export.checks.read_csv(path)
    rows = table.index
    if "scenario" in table.columns:
        rows = table.index[table["scenario"] == "all"]
    table.loc[rows[0], column] = value
    export._write_csv(path, table)


# --- What is written ------------------------------------------------------------


def test_the_folder_holds_exactly_the_listed_files_under_the_size_limit(exported):
    assert set(contents(exported)) == set(export.tables.published_files())
    assert sum(map(len, contents(exported).values())) < 5_000_000
    export.checks.check_published(exported)


def test_another_run_writes_the_same_bytes(exported, sources, tmp_path):
    export.run(out_dir=tmp_path / "again", **sources)
    export.run(out_dir=tmp_path / "again", **sources)

    assert contents(tmp_path / "again") == contents(exported)


def test_tables_copy_the_digits_of_the_result_files(exported):
    for table in export.tables.TABLES:
        source = export.checks.read_csv(config.RESULTS_DIR / table.source)
        for column, values in table.keep:
            source = source[source[column].isin(values)]
        written = export.checks.read_csv(exported / table.name)

        assert written.values.tolist() == source[list(table.kinds)].values.tolist(), table.name


def test_every_published_column_is_described(exported):
    manifest = json.loads((exported / export.tables.MANIFEST_FILE).read_text(encoding="utf-8"))
    readme = (exported / export.tables.README_FILE).read_text(encoding="utf-8")

    listed = {entry["file"]: entry for entry in manifest["files"]}
    assert set(listed) == set(export.tables.published_files()) - {
        export.tables.MANIFEST_FILE,
        export.tables.README_FILE,
        export.tables.LICENSE_FILE,
    }
    for name, entry in listed.items():
        assert f"## {name}" in readme
        if name.endswith((".csv", ".parquet")):
            found = (
                pq.read_schema(exported / name).names
                if name.endswith(".parquet")
                else list(export.checks.read_csv(exported / name).columns)
            )
            assert list(entry["columns"]) == found
            assert all(entry["columns"].values())
    assert manifest["usd_to_vnd"] == config.USD_TO_VND
    assert "CC BY-NC 4.0" in (exported / export.tables.LICENSE_FILE).read_text(encoding="utf-8")


def roadmaps(postings, catalog) -> list:
    return [
        roadmap.recommend(postings, catalog, held, role, min_skills=1)
        for held in roadmap_sensitivity.PROFILES.values()
        for role in (None, *roadmap.ROLES)
    ]


def test_roadmaps_from_the_export_equal_those_from_the_warehouse(
    exported, built_pipeline, monkeypatch
):
    built_pipeline.use(monkeypatch)
    monkeypatch.setattr(roadmap, "MIN_POSTINGS", 1)  # the fixture has few postings
    postings, catalog = roadmap_sensitivity.load()

    published = roadmaps(
        pd.read_parquet(exported / export.tables.POSTINGS_FILE),
        pd.read_csv(exported / export.tables.CATALOG_FILE),
    )

    assert published == roadmaps(postings, catalog)
    assert any(result.steps for result in published)
    assert len(pd.read_parquet(exported / export.tables.POSTINGS_FILE)) == len(postings)


def test_posting_numbers_and_order_do_not_depend_on_the_ids(
    exported, sources, built_pipeline, tmp_path
):
    reversed_ids = tmp_path / "reversed.duckdb"
    shutil.copy(built_pipeline.warehouse, reversed_ids)
    with duckdb.connect(str(reversed_ids)) as connection:
        for table in ("fact_postings", "bridge_posting_skill"):
            connection.execute(f"update {table} set id = 1000000000 - id")

    export.run(out_dir=tmp_path / "out", **{**sources, "warehouse": reversed_ids})

    name = export.tables.POSTINGS_FILE
    assert (tmp_path / "out" / name).read_bytes() == (exported / name).read_bytes()
    assert pq.read_schema(exported / name).names == [
        "posting_no",
        "role",
        "is_entry_level",
        "skills",
    ]


def test_the_published_model_predicts_as_the_original_and_holds_no_names(exported, model_dir):
    profile = {"role": "Data Analyst", "experience_years": 1.0, "skills": ["SQL"]}

    published = predict.load_model(exported)

    assert published.predict(**profile) == predict.load_model(model_dir).predict(**profile)
    name = settings.MODEL_FILE
    assert (exported / name).read_bytes() == (model_dir / name).read_bytes()
    content = export.checks.zlib.decompress((exported / name).read_bytes())
    for private in ("Giả Lập Tím", "bí mật", COMPANY_HASH):
        assert private.encode() not in content


# --- What is refused ----------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("0912 345 678", "phone number"),
        ("+84912345678", "phone number"),
        ("tuyen.dung@example.com", "email address"),
        ("https://example.com/job", "URL"),
        (COMPANY_HASH, "hash of 32"),
        ("Python " * 20, "longer than"),
        ("Công ty TNHH Giả Lập Tím", "not a known skill"),
    ],
)
def test_private_text_is_blocked_and_the_old_folder_stays(
    previous, sources, results, value, message
):
    change_cell(results / "c_skills_by_role.csv", "skill", value)

    assert_blocked(previous, {**sources, "results_dir": results}, message)


@pytest.mark.parametrize("value", ["0912345678", "84912345678", "nhiều", COMPANY_HASH])
def test_a_number_column_accepts_only_plain_numbers(previous, sources, results, value):
    change_cell(results / "c_skills_by_role.csv", "count", value)

    assert_blocked(previous, {**sources, "results_dir": results}, "not a plain number")


@pytest.mark.parametrize(
    "column", ["company_name", "company_key", "job_title", "id", "content_md5", "location"]
)
def test_a_private_column_is_blocked_even_when_listed(
    previous, sources, results, monkeypatch, column
):
    table = next(t for t in export.tables.TABLES if t.name == "roles_entry.csv")
    source = export.checks.read_csv(results / table.source).assign(**{column: "1"})
    export._write_csv(results / table.source, source)
    changed = replace(table, columns=f"{table.columns} {column}")
    monkeypatch.setattr(
        export.tables, "TABLES", tuple(changed if t is table else t for t in export.tables.TABLES)
    )
    monkeypatch.setitem(export.tables.COLUMN_HELP, column, "x")

    assert_blocked(previous, {**sources, "results_dir": results}, "private columns")


def test_a_column_that_is_not_listed_is_blocked(previous, sources, monkeypatch):
    write = export._write_csv
    monkeypatch.setattr(export, "_write_csv", lambda path, t: write(path, t.assign(extra="1")))
    monkeypatch.setattr(
        export.documents, "manifest_of", lambda folder: {"usd_to_vnd": 1, "files": []}
    )

    assert_blocked(previous, sources, "other columns than allowed")


def test_a_file_that_is_not_listed_is_blocked(previous, sources, monkeypatch):
    build = export._build

    def build_and_add(folder, *args):
        build(folder, *args)
        (folder / "notes.txt").write_text("x", encoding="utf-8")

    monkeypatch.setattr(export, "_build", build_and_add)

    assert_blocked(previous, sources, "files differ")


def test_a_folder_over_the_size_limit_is_blocked(previous, sources, monkeypatch):
    monkeypatch.setattr(export.checks, "SIZE_LIMIT_BYTES", 1000)

    assert_blocked(previous, sources, "over the limit")


def test_a_phone_number_in_the_licence_text_is_blocked(previous, sources, monkeypatch):
    monkeypatch.setattr(export.documents, "LICENSE_TEXT", "Liên hệ 0912345678\n")

    assert_blocked(previous, sources, "phone number")


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ({"form": {"note": "Công ty Giả Lập Tím"}}, "not a known json"),
        ({"company_name": 1}, "private key"),
        ({"note": "0912345678"}, "phone number"),
    ],
)
def test_private_values_in_a_json_result_are_blocked(previous, sources, results, content, message):
    path = results / "eval_test.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["tasks"] = content
    path.write_text(json.dumps(document), encoding="utf-8")

    assert_blocked(previous, {**sources, "results_dir": results}, message)


@pytest.mark.parametrize(
    ("statement", "message"),
    [
        ("update dim_skill set skill = 'Công ty Giả Lập Tím' where skill = 'SQL'", "known skill"),
        (
            "update bridge_posting_skill set skill = 'Công ty Giả Lập Tím' where id in "
            "(select id from fact_postings where is_data_ai and in_current_scope)",
            "known skill",
        ),
        (
            "update fact_postings set role = '0912345678' where is_data_ai and in_current_scope",
            "phone number",
        ),
    ],
)
def test_unknown_values_in_the_warehouse_are_blocked(
    previous, sources, built_pipeline, tmp_path, statement, message
):
    warehouse = tmp_path / "changed.duckdb"
    shutil.copy(built_pipeline.warehouse, warehouse)
    with duckdb.connect(str(warehouse)) as connection:
        connection.execute(statement)

    assert_blocked(previous, {**sources, "warehouse": warehouse}, message)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda m: replace(m, skills=(*m.skills, "Công ty Giả Lập Tím")), "not a known skill"),
        (
            lambda m: replace(m, similar={("Khác", COMPANY_HASH, frozenset()): 1}),
            "hash of 32",
        ),
        (lambda m: made_up_model(detailed=True), "not the web form version"),
        (lambda m: replace(m, roles=("tuyen@example.com",)), "email address"),
    ],
)
def test_a_model_holding_anything_else_is_blocked(previous, sources, tmp_path, change, message):
    folder = tmp_path / "bad_model"
    train._save_model(folder, change(made_up_model()))

    assert_blocked(previous, {**sources, "model_dir": folder}, message)


def test_a_hidden_address_in_the_model_file_is_blocked(previous, sources, tmp_path):
    model = made_up_model()
    model.fitted.space.note = "tuyen@example.com"
    folder = tmp_path / "bad_model"
    train._save_model(folder, model)

    assert_blocked(previous, {**sources, "model_dir": folder}, "bytes that look like")


# --- Missing inputs and interrupted runs ------------------------------------------


@pytest.mark.parametrize(
    ("name", "command"),
    [
        ("b_b1_salary_year.csv", "analysis.b_salary"),
        ("c5_summary.json", "analysis.c5_skill_premium"),
        ("model_errors.csv", "vnjobs train"),
        ("eval_test.json", "git checkout"),
    ],
)
def test_a_missing_result_file_names_the_command(previous, sources, results, name, command):
    (results / name).unlink()

    assert_blocked(previous, {**sources, "results_dir": results}, command)


def test_missing_warehouse_and_model_name_the_command(previous, sources, tmp_path):
    assert_blocked(previous, {**sources, "warehouse": tmp_path / "no.duckdb"}, "vnjobs build")
    assert_blocked(previous, {**sources, "model_dir": tmp_path}, "vnjobs train")


def test_an_incomplete_or_empty_warehouse_is_reported(previous, sources, built_pipeline, tmp_path):
    empty = tmp_path / "empty.duckdb"
    duckdb.connect(str(empty)).close()
    assert_blocked(previous, {**sources, "warehouse": empty}, "vnjobs build")

    none = tmp_path / "none.duckdb"
    shutil.copy(built_pipeline.warehouse, none)
    with duckdb.connect(str(none)) as connection:
        connection.execute("update fact_postings set is_data_ai = false")
    assert_blocked(previous, {**sources, "warehouse": none}, "no Data/AI posting")


@pytest.mark.parametrize(
    ("name", "change", "message"),
    [
        ("b_b1_price_index.csv", lambda t: t.drop(columns="year"), "lacks the columns"),
        ("c_entry_by_role.csv", lambda t: t.assign(scenario="x"), "has no row"),
    ],
)
def test_a_result_file_of_another_shape_is_reported(
    previous, sources, results, name, change, message
):
    export._write_csv(results / name, change(export.checks.read_csv(results / name)))

    assert_blocked(previous, {**sources, "results_dir": results}, message)


def test_a_json_result_without_an_expected_key_is_reported(previous, sources, results):
    (results / "c5_summary.json").write_text("{}", encoding="utf-8")

    assert_blocked(previous, {**sources, "results_dir": results}, "lacks the keys")


def test_a_failed_swap_keeps_the_old_folder(previous, sources, monkeypatch):
    rename = os.replace

    def fail_on_new_folder(source, target):
        if "-new-" in Path(source).name:
            raise PermissionError("in use")
        rename(source, target)

    monkeypatch.setattr(export.os, "replace", fail_on_new_folder)

    assert_blocked(previous, sources, "was not replaced")


def test_a_folder_left_aside_by_a_killed_run_is_restored(previous, sources, tmp_path):
    previous.rename(previous.with_name(f".{previous.name}-old"))

    with pytest.raises(VnjobsError):
        export.run(out_dir=previous, **{**sources, "warehouse": tmp_path / "no.duckdb"})

    assert (previous / export.tables.LICENSE_FILE).read_text(encoding="utf-8") == "old"


def test_a_folder_with_other_files_is_not_replaced(sources, tmp_path):
    (tmp_path / "mine.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(VnjobsError, match="holds other files"):
        export.run(out_dir=tmp_path, **sources)
    assert (tmp_path / "mine.txt").exists()


def test_the_export_command_uses_the_folders_of_the_run(
    built_pipeline, model_dir, tmp_path, monkeypatch, capsys
):
    built_pipeline.use(monkeypatch)
    monkeypatch.setattr(config, "PUBLISHED_DIR", tmp_path / "published")
    monkeypatch.setattr(train, "default_model_dir", lambda: model_dir)

    assert cli.main(["export"]) == 0
    assert f"export: {len(export.tables.published_files())} files" in capsys.readouterr().out
    assert (tmp_path / "published" / export.tables.MANIFEST_FILE).is_file()


# --- The committed folder -------------------------------------------------------

PUBLISHED = config.PUBLISHED_DIR


def test_the_committed_folder_passes_every_privacy_check():
    export.checks.check_published(PUBLISHED)

    assert sum(path.stat().st_size for path in PUBLISHED.iterdir()) < export.checks.SIZE_LIMIT_BYTES


def test_the_committed_folder_matches_the_result_files():
    for table in export.tables.TABLES:
        expected = export.select_rows(table, config.RESULTS_DIR)
        written = export.checks.read_csv(PUBLISHED / table.name)
        pd.testing.assert_frame_equal(written, expected, obj=table.name)
    for document in export.tables.DOCUMENTS:
        source = json.loads((config.RESULTS_DIR / document.source).read_text(encoding="utf-8"))
        written = json.loads((PUBLISHED / document.name).read_text(encoding="utf-8"))
        assert written == {key: source[key] for key in document.keys}, document.name


def test_the_committed_postings_reproduce_the_published_roadmaps():
    postings = pd.read_parquet(PUBLISHED / export.tables.POSTINGS_FILE)
    catalog = pd.read_csv(PUBLISHED / export.tables.CATALOG_FILE)
    expected = pd.read_csv(config.RESULTS_DIR / "roadmap_sensitivity.csv")
    expected = expected[expected["scenario"] == "base"]

    assert len(postings) == pd.read_csv(PUBLISHED / "roles_totals.csv")["n"].item()
    for row in expected.itertuples():
        role = None if row.role == roadmap_sensitivity.ALL_ROLES else row.role
        held = roadmap_sensitivity.PROFILES[row.profile]
        result = roadmap.recommend(postings, catalog, held, role)

        assert result.n_postings == row.n_postings
        assert [step.skill for step in result.steps] == [
            name for name in (row.skill_1, row.skill_2, row.skill_3) if isinstance(name, str)
        ]
    assert len(expected) == 25


def test_the_committed_model_loads_and_estimates():
    estimate = predict.load_model(PUBLISHED).predict(role="Data Analyst", skills=["SQL"])

    assert 0 < estimate.low <= estimate.middle <= estimate.high
