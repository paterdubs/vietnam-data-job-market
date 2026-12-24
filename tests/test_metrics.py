"""Metrics on invented data only. Nothing here reads the labelled splits."""

import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from vnjobs import config
from vnjobs.evaluate import metrics, sample

REPORT = config.PROJECT_ROOT / "reports" / "evaluation.md"


def load_app():
    spec = importlib.util.spec_from_file_location(
        "label_app_for_metrics", config.PROJECT_ROOT / "tools" / "label_app.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")


def review(identifier: int, decision: str, second: int, **label) -> dict:
    return {
        "id": identifier,
        "decision": decision,
        "reviewed_at": f"2030-01-01T10:00:{second:02d}",
        **label,
    }


@pytest.fixture
def reviewed_root(tmp_path: Path) -> Path:
    jsonl(
        tmp_path / "dev" / "roles.jsonl",
        [{"id": 1, "role": "BI", "reviewed": False}, {"id": 2, "role": "Khác", "reviewed": False}],
    )
    jsonl(
        tmp_path / "dev" / "roles.reviewed.jsonl",
        [
            review(1, "accepted", 0, role="BI", blind=True, first_choice="BI"),
            review(2, "edited", 8, role="Data Analyst", blind=True, first_choice="Data Analyst"),
        ],
    )
    jsonl(
        tmp_path / "dev" / "skills.jsonl",
        [{"id": i, "skills": ["SQL"], "extra_skills": [], "reviewed": False} for i in (3, 4, 5)],
    )
    jsonl(
        tmp_path / "dev" / "skills.reviewed.jsonl",
        [
            review(3, "accepted", 0, skills=["SQL"], extra_skills=[]),
            review(4, "edited", 2, skills=["Python"], extra_skills=["X"]),
            review(5, "accepted", 12, skills=["SQL"], extra_skills=[]),
        ],
    )
    return tmp_path


@pytest.mark.parametrize("task", ["roles", "skills"])
def test_final_labels_match_the_labelling_tool(reviewed_root, task):
    app = load_app()

    assert metrics.final_labels("dev", task, reviewed_root) == app.merged_labels(
        "dev", task, reviewed_root
    )


def test_a_skipped_item_stops_the_scoring(reviewed_root):
    jsonl(reviewed_root / "dev" / "roles.reviewed.jsonl", [review(1, "skipped", 0)])

    with pytest.raises(metrics.EvaluationError, match="skipped"):
        metrics.final_labels("dev", "roles", reviewed_root)


def test_a_partly_reviewed_task_stops_the_scoring(reviewed_root):
    jsonl(reviewed_root / "dev" / "roles.reviewed.jsonl", [review(1, "accepted", 0, role="BI")])

    with pytest.raises(metrics.EvaluationError, match="1 of 2"):
        metrics.final_labels("dev", "roles", reviewed_root)


def test_review_facts_count_what_changed(reviewed_root):
    roles = metrics.review_facts("dev", "roles", reviewed_root)
    skills = metrics.review_facts("dev", "skills", reviewed_root)

    assert (roles["reviewed"], roles["changed"], roles["blind"]) == (2, 1, 2)
    assert roles["first_choice_differs"] == 1
    assert (skills["changed"], skills["skills_added"], skills["skills_removed"]) == (1, 1, 1)
    assert skills["extra_skills_added"] == 1
    assert skills["median_seconds_between_saves"] == 6  # gaps of 2 and 10 seconds


def test_wilson_interval_of_a_known_proportion():
    # 8 of 10: centre (0.8 + 0.19207) / 1.38415, half width 0.22643
    assert metrics.wilson(8, 10) == pytest.approx([0.4902, 0.9433], abs=1e-4)
    assert metrics.wilson(0, 0) is None
    assert metrics.wilson(10, 10)[1] == pytest.approx(1.0)


def test_prf_from_counts():
    assert metrics.prf(3, 4, 6) == pytest.approx({"precision": 0.75, "recall": 0.5, "f1": 0.6})
    assert metrics.prf(0, 0, 2)["precision"] is None


def test_bootstrap_is_reproducible_and_brackets_the_estimate():
    counts = np.array([(2, 2, 3), (1, 2, 1), (4, 4, 4), (0, 1, 2)], dtype=float)

    intervals = metrics.bootstrap(counts)

    assert intervals == metrics.bootstrap(counts)
    assert intervals["precision"][0] <= 7 / 9 <= intervals["precision"][1]
    assert intervals["recall"][0] <= 7 / 10 <= intervals["recall"][1]


def test_weights_scale_by_stratum():
    plan = {
        "tasks": {
            "roles": {
                "strata": {
                    "a": {"population": 30, "sampled": 1},
                    "b": {"population": 10, "sampled": 1},
                },
                "samples": {"1": "a", "2": "b"},
            }
        }
    }

    weights = metrics.stratum_weights(plan, "roles", [1, 2])

    assert weights == [30, 10]
    assert metrics.weighted_share([True, False], weights) == 0.75
    with pytest.raises(metrics.EvaluationError):
        metrics.stratum_weights(plan, "roles", [1])


def test_skill_scores_count_hits_misses_and_unmeasured_labels():
    labels = [
        {"id": 1, "skills": ["SQL", "Python"], "extra_skills": ["Foo"]},
        {"id": 2, "skills": ["Excel"], "extra_skills": []},
    ]

    summary, table, errors = metrics.score_skills(
        labels, {1: {"SQL", "R"}, 2: {"Excel"}}, [1.0, 3.0], ["data_title", "it_industry"]
    )

    assert (summary["tp"], summary["fp"], summary["fn"]) == (2, 1, 1)
    assert summary["weighted"]["precision"] == pytest.approx(4 / 5)
    assert summary["by_domain"]["it_industry"]["precision"] == 1.0
    assert summary["unmeasured"]["share_of_all_skill_labels"] == 0.25
    assert {row["skill"] for row in table} == {"SQL", "Python", "R", "Excel"}
    assert [(e["kind"], e["label"]) for e in errors] == [("fp", "R"), ("fn", "Python")]


def test_a_non_canonical_skill_label_is_refused():
    labels = [{"id": 1, "skills": ["Sequel"], "extra_skills": []}]

    with pytest.raises(metrics.EvaluationError, match="canonical"):
        metrics.score_skills(labels, {1: set()}, [1.0], ["data_title"])


def test_role_scores_separate_exact_and_group_matches():
    labels = [
        {"id": 1, "role": "BI"},
        {"id": 2, "role": "Data Analyst"},
        {"id": 3, "role": "Khác"},
        {"id": 4, "role": "Data Engineer"},
    ]
    guesses = {1: "BI", 2: "BI", 3: "BI", 4: "Khác"}

    summary, errors = metrics.score_roles(labels, guesses, [1.0] * 4)

    assert summary["data_ai_exact"]["precision"] == pytest.approx(1 / 3)
    assert summary["data_ai_exact"]["recall"] == pytest.approx(1 / 3)
    assert summary["data_ai_binary"]["precision"] == pytest.approx(2 / 3)
    assert summary["by_role"]["BI"]["recall"] == 1.0
    assert sum(map(sum, summary["confusion"])) == 4
    assert [e["id"] for e in errors] == [2, 3, 4]


def test_salary_needs_every_field_and_provinces_need_the_same_set():
    truth = {"id": 1, **metrics.predict_salary("10 - 20 triệu")}
    assert truth["status"] == "ok" and truth["min"] == 10_000_000
    wrong = {**metrics.predict_salary("10 - 20 triệu"), "max": 1}

    summary, errors = metrics.score_salary([truth], {1: wrong}, [1.0])

    assert (summary["correct"], summary["status_only"]["correct"]) == (0, 1)
    assert errors[0]["label"] == "max"
    places = [{"id": 2, "provinces": [{"province": "Hà Nội", "old_provinces": []}]}]
    summary, errors = metrics.score_provinces(
        places, {2: [{"province": "Hà Nội", "old_provinces": ["Hà Nội"]}]}, [1.0]
    )
    assert (summary["correct"], summary["with_old_provinces"]["correct"]) == (1, 0)
    assert errors[0]["kind"] == "old_only"


def test_errors_are_picked_from_every_task_in_turn():
    errors = [
        {"task": task, "id": i, "kind": "wrong", "label": ""}
        for task, count in (("skills", 30), ("roles", 2), ("salary", 1))
        for i in range(count)
    ]

    chosen = metrics.pick_errors(errors, limit=8)

    assert [e["task"] for e in chosen].count("skills") == 5
    assert chosen == metrics.pick_errors(list(reversed(errors)), limit=8)


@pytest.fixture
def tiny_split(tmp_path: Path) -> tuple[Path, Path]:
    """One invented posting that serves as the only item of all four tasks."""
    raw = tmp_path / "raw.parquet"
    pq.write_table(
        pa.Table.from_pylist(
            [
                {
                    "id": 7,
                    "job_title": "Data Analyst",
                    "salary": "10 - 20 triệu",
                    "location": "Hà Nội",
                    "job_description": "Viết truy vấn SQL.",
                    "requirements": "Biết Python.",
                }
            ]
        ),
        raw,
    )
    folder = tmp_path / "labels" / "test"
    jsonl(folder / "skills.jsonl", [{"id": 7, "skills": ["Python", "SQL"], "extra_skills": []}])
    jsonl(folder / "roles.jsonl", [{"id": 7, "role": "Data Analyst"}])
    jsonl(folder / "salary.jsonl", [{"id": 7, **metrics.predict_salary("10 - 20 triệu")}])
    jsonl(
        folder / "provinces.jsonl",
        [{"id": 7, "provinces": [{"province": "Hà Nội", "old_provinces": ["Hà Nội"]}]}],
    )
    block = {
        "strata": {"data_title|x": {"population": 5, "sampled": 1}},
        "samples": {"7": "data_title|x"},
    }
    plan = {"seed": sample.SEED, "tasks": {task: block for task in sample.TASKS}}
    (folder / "plan.json").write_text(json.dumps(plan), "utf-8")
    return tmp_path / "labels", raw


def test_the_command_writes_counts_without_posting_text(tiny_split, tmp_path, capsys):
    labels, raw = tiny_split
    results = tmp_path / "results"
    arguments = [
        "--split", "test", "--labels-dir", str(labels), "--raw-file", str(raw),
        "--results-dir", str(results),
    ]  # fmt: skip

    metrics.main(arguments)

    text = (results / "eval_test.json").read_text(encoding="utf-8")
    result = json.loads(text)
    assert all(row["passed"] for row in result["verdicts"])
    assert result["review"] == {"roles": None, "skills": None}
    assert "truy vấn" not in text and "Biết Python" not in text
    assert (results / "eval_test_skills.csv").is_file()
    # A second run of the test split has to be asked for.
    with pytest.raises(SystemExit, match="scored once"):
        metrics.main(arguments)
    metrics.main([*arguments, "--overwrite"])


def numbers_of(value, found: set[str]) -> set[str]:
    """Every way the report may print the ratios of a result file."""
    if isinstance(value, dict):
        for item in value.values():
            numbers_of(item, found)
    elif isinstance(value, list):
        for item in value:
            numbers_of(item, found)
    elif isinstance(value, float):
        found.add(f"{value:.3f}".replace(".", ","))
        found.add(f"{value * 100:.1f}".replace(".", ","))
    return found


def test_every_decimal_in_the_report_comes_from_the_result_files():
    found: set[str] = set()
    for split in sample.SPLITS:
        path = config.RESULTS_DIR / f"eval_{split}.json"
        numbers_of(json.loads(path.read_text(encoding="utf-8")), found)
    # Section numbers and version-like text carry no comma, so every match is a figure.
    printed = set(re.findall(r"(?<![\w.,])\d+,\d+(?![\w,])", REPORT.read_text(encoding="utf-8")))

    assert printed, "the report holds no figures"
    assert printed <= found, sorted(printed - found)
