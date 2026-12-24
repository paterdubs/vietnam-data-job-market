"""Sampling and label files. Everything here runs on synthetic data or committed labels."""

import json
import re
from pathlib import Path

import duckdb
import pytest

from vnjobs.evaluate import sample as s

GUIDE = Path(__file__).resolve().parents[1] / "docs" / "LABELING_GUIDE.md"


def _candidates(count: int, domain: str = "d", cells: int = 3) -> list[s.Candidate]:
    return [
        s.Candidate(i, domain, f"cell{i % cells}", (f"id:{i}", f"value:{i}"))
        for i in range(1, count + 1)
    ]


def test_draw_is_repeatable_and_ignores_row_order():
    rows = _candidates(200)

    first = s.draw("t", rows, {"d": 20}, {})
    second = s.draw("t", list(reversed(rows)), {"d": 20}, {})

    assert first == second


def test_draw_changes_with_the_seed():
    rows = _candidates(200)

    assert s.draw("t", rows, {"d": 20}, {}, seed=1) != s.draw("t", rows, {"d": 20}, {}, seed=2)


def test_draw_fills_every_stratum_in_both_splits():
    samples, population = s.draw("t", _candidates(300), {"d": 30}, {})

    assert sorted(population) == ["d|cell0", "d|cell1", "d|cell2"]
    assert sum(population.values()) == 300
    for split in s.SPLITS:
        assert len(samples[split]) == 30
        assert set(samples[split].values()) == set(population)


def test_draw_keeps_shared_keys_on_one_side():
    rows = [
        s.Candidate(i, "d", "c", (f"id:{i}", f"company:{i % 40}", f"content:{i % 70}"))
        for i in range(400)
    ]
    by_id = {row.id: row for row in rows}

    samples, _ = s.draw("t", rows, {"d": 15}, {})

    keys = {split: {k for i in samples[split] for k in by_id[i].keys} for split in s.SPLITS}
    assert not keys["dev"] & keys["test"]


def test_draw_respects_keys_taken_by_an_earlier_task():
    owners = {f"value:{i}": "test" for i in range(1, 100)}

    samples, _ = s.draw("t", _candidates(200), {"d": 20}, owners)

    assert all(identifier >= 100 for identifier in samples["dev"])


def test_draw_fails_clearly_when_a_stratum_runs_out():
    owners = {f"value:{i}": "test" for i in range(1, 101)}

    with pytest.raises(ValueError, match="lacks samples"):
        s.draw("t", _candidates(100), {"d": 10}, owners)


def test_draw_fails_clearly_without_candidates():
    with pytest.raises(ValueError, match="cannot draw|no candidates"):
        s.draw("t", [], {"d": 5}, {})


def test_allocate_gives_small_strata_a_higher_rate():
    allocation = s.allocate({"big": 10_000, "small": 100}, 22)

    assert allocation == {"big": 20, "small": 2}
    assert allocation["small"] / 100 > allocation["big"] / 10_000


def test_allocate_refuses_more_than_half_of_the_population():
    with pytest.raises(ValueError, match="cannot draw"):
        s.allocate({"a": 6, "b": 6}, 7)


def test_small_cells_are_pooled_into_rest():
    strata = s.pool_small_cells({"big": 500, "tiny": 3, "small": 4, "other": 9}, 20)

    assert strata["big"] == "big"
    assert {strata["tiny"], strata["small"], strata["other"]} == {"rest"}


@pytest.mark.parametrize(
    "number",
    [
        "0912345678",
        "0912.345.678",
        "0912 345 678",
        "0912-345-678",
        "(028) 3812 3456",
        "+84912345678",
        "+84 912 345 678",
        "+84 (0) 912 345 678",
        "84912345678",
        "1900 1234",
    ],
)
def test_phone_numbers_are_masked(number):
    masked = s.mask_phones(f"Lien he {number} de ung tuyen")

    assert "[phone]" in masked
    assert not re.search(r"\d{3}[ .\-]?\d{3}", masked)


def test_phone_number_glued_to_letters_is_masked():
    assert s.mask_phones("zalo0912345678nhe") == "zalo[phone]nhe"


@pytest.mark.parametrize(
    "amount",
    [
        "10.000.000 - 15.000.000 VND",
        "0 - 30.000.000",
        "18000000 VND",
        "7 - 10 triệu",
        "1,800,000",
        "2025 - 2026",
    ],
)
def test_amounts_survive_masking(amount):
    assert s.mask_phones(amount) == amount


def test_email_is_masked():
    assert s.mask_phones("gui cv: hr.team@example.com.vn") == "gui cv: [email]"


def test_normalize_title_ignores_case_accents_and_punctuation():
    assert s.normalize_title("Kỹ Sư Dữ Liệu (Data)") == s.normalize_title("ky su du lieu - data")


def test_save_and_load_labels_round_trip(tmp_path):
    rows = [{"id": 2, "role": "BI"}, {"id": 1, "role": "Khác"}]

    s.save_labels("dev", "roles", rows, root=tmp_path)

    assert s.load_labels("dev", "roles", root=tmp_path) == [rows[1], rows[0]]
    assert b"\r" not in s.labels_path("dev", "roles", tmp_path).read_bytes()


def test_unknown_split_or_task_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="unknown split or task"):
        s.labels_path("train", "roles", tmp_path)


def test_load_content_masks_phones_and_reports_missing_ids(tmp_path):
    raw = tmp_path / "postings.parquet"
    with duckdb.connect() as connection:
        connection.execute(
            "create table t as select 7::bigint as id, 'Analyst' as job_title, "
            "'10 triệu' as salary, 'Hà Nội' as location, 'Gọi 0912345678' as job_description, "
            "null::varchar as requirements"
        )
        connection.execute(f"copy t to '{raw.as_posix()}' (format parquet)")

    content = s.load_content([7], raw_file=raw)

    assert content[7]["job_description"] == "Gọi [phone]"
    assert content[7]["requirements"] == ""
    with pytest.raises(ValueError, match="1 sampled ids"):
        s.load_content([7, 8], raw_file=raw)


def test_every_skill_name_is_unique():
    assert len(set(s.SKILLS)) == len(s.SKILLS)


def test_guide_lists_the_same_skills_as_the_code():
    table = GUIDE.read_text(encoding="utf-8").split("### Danh sách tên chuẩn")[1]
    table = table.split("## 5.")[0]
    listed = [
        name.strip()
        for line in table.splitlines()
        if line.startswith("|") and not line.startswith(("| Nhóm", "|---"))
        for name in line.split("|")[2].split(",")
    ]

    assert listed == list(s.SKILLS)


def test_thirty_four_provinces():
    assert len(s.PROVINCE_MERGERS) == 34
    assert sum(map(len, s.PROVINCE_MERGERS.values())) == 63


# Committed label files. Assertions compare booleans and counts so that a failure never
# prints an id or a label of the held-out split.

LABEL_FIELDS = {
    "skills": {"skills", "extra_skills"},
    "roles": {"role"},
    "salary": set(s.SALARY_FIELDS),
    "provinces": {"provinces"},
}


def _is_amount(value: object) -> bool:
    return value is None or (isinstance(value, (int, float)) and value >= 0)


def _valid(task: str, row: dict) -> bool:
    if task == "skills":
        listed, extra = row["skills"], row["extra_skills"]
        return (
            set(listed) <= set(s.SKILLS)
            and listed == sorted(set(listed))
            and extra == sorted(set(extra))
            and not {x.lower() for x in extra} & {x.lower() for x in s.SKILLS}
            and all(0 < len(x) <= 40 for x in extra)
        )
    if task == "roles":
        return row["role"] in s.ROLES
    if task == "salary":
        return (
            _is_amount(row["min"])
            and _is_amount(row["max"])
            and row["currency"] in s.CURRENCIES
            and row["period"] in s.PERIODS
            and row["status"] in s.SALARY_STATUSES
            and isinstance(row["is_one_sided"], bool)
        )
    return bool(row["provinces"]) and all(
        set(item) == {"province", "old_provinces"}
        and (
            (item["province"] == s.UNKNOWN_PROVINCE and not item["old_provinces"])
            or (
                item["province"] in s.PROVINCE_MERGERS
                and set(item["old_provinces"]) <= set(s.PROVINCE_MERGERS[item["province"]])
            )
        )
        for item in row["provinces"]
    )


@pytest.mark.parametrize("split", s.SPLITS)
@pytest.mark.parametrize("task", s.TASKS)
def test_label_file_is_complete_and_well_formed(split, task):
    rows = s.load_labels(split, task)
    plan = s.load_plan(split)["tasks"][task]
    ids = [row["id"] for row in rows]

    assert len(rows) == s.SIZES[task]
    assert len(set(ids)) == len(ids)
    same_ids = {str(i) for i in ids} == set(plan["samples"])
    assert same_ids, "label ids differ from the sampling plan"
    fields = {"id", "labeler", "reviewed"} | LABEL_FIELDS[task]
    assert sum(set(row) != fields for row in rows) == 0
    assert sum(not _valid(task, row) for row in rows) == 0
    assert sum(not isinstance(row["reviewed"], bool) for row in rows) == 0
    assert sum(not row["labeler"] for row in rows) == 0


@pytest.mark.parametrize("split", s.SPLITS)
def test_plan_records_population_and_sample_of_every_stratum(split):
    plan = s.load_plan(split)

    assert plan["seed"] == s.SEED
    for task in s.TASKS:
        strata = plan["tasks"][task]["strata"]
        drawn = list(plan["tasks"][task]["samples"].values())
        assert all(row["sampled"] == drawn.count(name) for name, row in strata.items())
        assert all(1 <= row["sampled"] <= row["population"] for row in strata.values())
        assert sum(row["sampled"] for row in strata.values()) == s.SIZES[task]


def test_dev_and_test_share_no_id():
    ids = {
        split: {int(i) for task in s.TASKS for i in s.load_plan(split)["tasks"][task]["samples"]}
        for split in s.SPLITS
    }

    assert len(ids["dev"] & ids["test"]) == 0


def test_label_files_carry_no_long_text():
    """A guard against posting content being pasted into a label file."""
    longest = 0
    for split in s.SPLITS:
        for task in s.TASKS:
            for row in s.load_labels(split, task):
                text = json.dumps(row, ensure_ascii=False)
                longest = max(longest, *map(len, re.findall(r'"[^"]*"', text)))

    assert longest <= 42
