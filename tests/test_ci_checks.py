"""The checks the continuous integration runs, on made-up repositories and reports."""

import importlib.util
import json
import shutil
import subprocess

import pytest

from vnjobs import VnjobsError, config

_SPEC = importlib.util.spec_from_file_location("ci_script", config.PROJECT_ROOT / "scripts/ci.py")
ci = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ci)

ROLE_LABEL = {"id": 1, "role": "BI", "labeler": "made_up", "reviewed": False}


def git(folder, *arguments):
    subprocess.run(["git", *arguments], cwd=folder, check=True, capture_output=True)


def add(folder, name: str, content: str = "x\n"):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    git(folder, "add", "--force", name)


@pytest.fixture
def repository(tmp_path):
    git(tmp_path, "init", "--quiet")
    shutil.copytree(config.PUBLISHED_DIR, tmp_path / "data" / "published")
    git(tmp_path, "add", "data/published")
    add(tmp_path, "data/labels/dev/roles.jsonl", json.dumps(ROLE_LABEL) + "\n")
    return tmp_path


def test_the_committed_files_of_this_project_pass():
    assert ci.data_problems(config.PROJECT_ROOT) == []


def test_a_clean_repository_passes(repository):
    assert ci.data_problems(repository) == []


@pytest.mark.parametrize(
    "name",
    [
        "data/raw/tinix.parquet",
        "data/interim/enrich/posting.parquet",
        "data/warehouse.duckdb",
        "data/notes.txt",
        "data/labels/test/new.jsonl",
        "backup.duckdb",
        "reports/rows.parquet",
    ],
)
def test_a_forbidden_file_is_named(repository, name):
    add(repository, name)

    [problem] = ci.data_problems(repository)

    assert problem.startswith(f"{name}: ")


def test_a_pinned_file_that_changed(repository):
    add(repository, "data/labels/test/roles.jsonl", "{}\n")

    assert ci.data_problems(repository) == [
        "data/labels/test/roles.jsonl: a pinned file has changed"
    ]


@pytest.mark.parametrize(
    "extra",
    [
        {"job_description": "made up"},
        {"role": "Made up text of a posting. " * 4},
        {"role": "call 0912 345 678"},
    ],
)
def test_posting_content_in_a_label_is_refused_and_not_repeated(repository, extra):
    add(repository, "data/labels/dev/roles.jsonl", json.dumps({**ROLE_LABEL, **extra}) + "\n")

    [problem] = ci.data_problems(repository)

    assert problem.startswith("data/labels/dev/roles.jsonl line 1: ")
    assert str(next(iter(extra.values()))) not in problem


def test_a_column_added_to_a_published_table(repository):
    path = repository / "data" / "published" / "roles_totals.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(f"{line},company_name" for line in lines), encoding="utf-8")

    [problem] = ci.data_problems(repository)

    assert "roles_totals.csv" in problem


def test_the_groups_hold_every_test_file_once():
    folder = config.PROJECT_ROOT / "tests"
    grouped = [
        path for group in (*ci.TEST_GROUPS, ci.REST_GROUP) for path in ci.test_files(group, folder)
    ]

    assert sorted(grouped) == sorted(folder.glob("test_*.py"))


def test_a_new_test_file_joins_the_last_group(tmp_path):
    (tmp_path / "test_new.py").touch()

    assert ci.test_files(ci.REST_GROUP, tmp_path) == [tmp_path / "test_new.py"]
    with pytest.raises(VnjobsError, match="are gone"):
        ci.test_files("model-app", tmp_path)


def report(tmp_path, cases: str):
    path = tmp_path / "report.xml"
    path.write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>", encoding="utf-8")
    return path


def test_a_skipped_test_fails_the_job(tmp_path, capsys):
    path = report(
        tmp_path,
        '<testcase classname="a" name="ran"/>'
        '<testcase classname="a" name="left_out"><skipped message="no data"/></testcase>',
    )

    assert ci.main(["no-skips", str(path)]) == 1
    assert capsys.readouterr().err == "ci: skipped: a::left_out\n"


def test_a_report_without_skips_passes(tmp_path):
    assert ci.main(["no-skips", str(report(tmp_path, '<testcase name="ran"/>'))]) == 0


def test_a_report_without_tests_fails(tmp_path):
    assert ci.main(["no-skips", str(report(tmp_path, ""))]) == 1


def test_the_fixture_build_refuses_the_real_folders(monkeypatch, capsys):
    monkeypatch.delenv(config.RAW_ENV_VAR, raising=False)

    assert ci.main(["warehouse"]) == 1
    assert config.RAW_ENV_VAR in capsys.readouterr().err
