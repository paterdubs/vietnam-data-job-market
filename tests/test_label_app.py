"""The label review tool, on synthetic drafts and a synthetic raw file only."""

import importlib.util
import json
import threading
from pathlib import Path

import duckdb
import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "tools" / "label_app.py"
_SPEC = importlib.util.spec_from_file_location("label_app", APP)
app = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(app)

ROLE_DRAFTS = [
    {"id": 1, "role": "Data Analyst", "labeler": "llm_draft", "reviewed": False},
    {"id": 2, "role": "BI", "labeler": "llm_draft", "reviewed": False},
    {"id": 3, "role": "Khác", "labeler": "llm_draft", "reviewed": False},
]
SKILL_DRAFTS = [
    {
        "id": i,
        "skills": ["Python", "SQL"],
        "extra_skills": ["ChatGPT"],
        "labeler": "llm_draft",
        "reviewed": False,
    }
    for i in (1, 2, 3)
]
HOSTILE = "<script>alert(1)</script> <img src=x onerror=alert(2)> [link](http://x) **b** & Python"


def _write_drafts(folder: Path, name: str, rows: list[dict]) -> None:
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    (folder / name).write_text(text, encoding="utf-8")


@pytest.fixture
def labels(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "labels"
    (root / "dev").mkdir(parents=True)
    _write_drafts(root / "dev", "roles.jsonl", ROLE_DRAFTS)
    _write_drafts(root / "dev", "skills.jsonl", SKILL_DRAFTS)
    raw = tmp_path / "postings.parquet"
    with duckdb.connect() as connection:
        connection.execute(
            "create table t (id bigint, job_title varchar, salary varchar, location varchar, "
            "job_description varchar, requirements varchar)"
        )
        for identifier in (1, 2, 3):
            connection.execute(
                "insert into t values (?, ?, '10 triệu', 'Hà Nội', ?, ?)",
                [identifier, f"Tiêu đề <b>số {identifier}</b>", HOSTILE, "Biết SQL, 0912345678"],
            )
        connection.execute(f"copy t to '{raw.as_posix()}' (format parquet)")
    # Every test must be redirected: the default is the held-out split.
    monkeypatch.setenv("VNJOBS_LABELS_DIR", str(root))
    monkeypatch.setenv("VNJOBS_LABEL_SPLIT", "dev")
    monkeypatch.setenv("VNJOBS_RAW_FILE", str(raw))
    return root


def _start(task: str = "roles", blind: bool = False) -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=30)
    at.session_state["task"] = task
    at.session_state["blind"] = blind
    at.run()
    assert not at.exception
    return at


def _click(at: AppTest, key: str) -> AppTest:
    at.button(key=key).click().run()
    assert not at.exception
    return at


def _saved(root: Path, task: str) -> dict[int, dict]:
    return app.read_reviews("dev", task, root)


def _page(at: AppTest) -> str:
    return "".join(element.proto.body for element in at.get("html"))


def _keys(at: AppTest) -> set[str]:
    return {button.key for button in at.button}


def test_accept_saves_and_moves_on_without_touching_the_draft(labels):
    draft_file = labels / "dev" / "roles.jsonl"
    before = draft_file.read_bytes()
    at = _start()

    _click(at, "ok_roles_1")

    assert _saved(labels, "roles")[1]["decision"] == "accepted"
    assert at.session_state["current_roles"] == 2
    assert draft_file.read_bytes() == before
    assert sorted(p.name for p in (labels / "dev").iterdir()) == [
        "roles.jsonl",
        "roles.reviewed.jsonl",
        "skills.jsonl",
    ]


def test_editing_a_role_records_the_new_label(labels):
    at = _start()

    _click(at, "edit_roles_1")
    _click(at, "role_3_1")

    record = _saved(labels, "roles")[1]
    assert (record["decision"], record["role"]) == ("edited", "Data Engineer")
    assert record["blind"] is False


def test_skip_is_not_a_review(labels):
    at = _start()

    _click(at, "skip_roles_1")

    assert _saved(labels, "roles")[1]["decision"] == "skipped"
    merged = app.merged_labels("dev", "roles", labels)
    assert merged[0] == ROLE_DRAFTS[0]


def test_back_returns_to_the_previous_item_and_fixes_a_mistake(labels):
    at = _start()
    _click(at, "ok_roles_1")

    _click(at, "prev")
    assert at.session_state["current_roles"] == 1
    _click(at, "edit_roles_1")
    _click(at, "role_2_1")

    assert _saved(labels, "roles")[1]["role"] == "BI"


@pytest.mark.parametrize("task", ["roles", "skills"])
def test_confirming_an_edited_item_keeps_the_edit(labels, task):
    at = _start(task)
    _click(at, f"edit_{task}_1")
    if task == "roles":
        _click(at, "role_2_1")
    else:
        at.multiselect(key="pick_1").unselect("SQL")
        _click(at, "save_1")
    saved = _saved(labels, task)[1]

    _click(at, "prev")
    _click(at, f"ok_{task}_1")

    record = _saved(labels, task)[1]
    assert record["decision"] == "edited"
    assert all(record[key] == saved[key] for key in app.LABEL_KEYS[task])


def test_reopening_resumes_at_the_first_unreviewed_item(labels):
    first = _start()
    _click(first, "ok_roles_1")
    _click(first, "skip_roles_2")

    second = _start()

    assert second.session_state["current_roles"] == 3
    assert set(_saved(labels, "roles")) == {1, 2}


def test_finishing_shows_the_summary_and_skipped_items_stay_reachable(labels):
    at = _start()
    _click(at, "ok_roles_1")
    _click(at, "skip_roles_2")
    _click(at, "ok_roles_3")

    assert "Đúng 2 · Sửa 0 · Bỏ qua 1" in at.info[0].value

    at.button_group(key="filter").set_value("skipped").run()
    assert at.session_state["current_roles"] == 2
    _click(at, "ok_roles_2")

    assert "đã duyệt cả 3 mục" in _start().success[0].value


def test_blind_mode_hides_the_draft_and_accepts_a_matching_pick(labels):
    at = _start(blind=True)

    assert not any("Nhãn sơ bộ:" in element.value for element in at.markdown)
    assert "ok_roles_1" not in _keys(at)
    _click(at, "role_1_1")

    record = _saved(labels, "roles")[1]
    assert (record["decision"], record["blind"], record["first_choice"]) == (
        "accepted",
        True,
        "Data Analyst",
    )


@pytest.mark.parametrize(
    ("button", "role", "decision"),
    [("keep_1", "Khác", "edited"), ("draft_1", "Data Analyst", "accepted")],
)
def test_blind_mode_asks_only_when_the_pick_differs(labels, button, role, decision):
    at = _start(blind=True)

    _click(at, "role_7_1")
    assert _saved(labels, "roles") == {}
    _click(at, button)

    record = _saved(labels, "roles")[1]
    assert (record["role"], record["decision"], record["first_choice"]) == (role, decision, "Khác")


def test_revising_keeps_how_the_item_was_first_seen(labels):
    at = _start(blind=True)
    _click(at, "role_1_1")

    _click(at, "prev")
    _click(at, "edit_roles_1")
    _click(at, "role_2_1")

    record = _saved(labels, "roles")[1]
    assert (record["role"], record["blind"], record["first_choice"]) == ("BI", True, "Data Analyst")


def test_skill_accept_stores_the_draft_lists(labels):
    at = _start("skills")

    _click(at, "ok_skills_1")

    record = _saved(labels, "skills")[1]
    assert record["decision"] == "accepted"
    assert (record["skills"], record["extra_skills"]) == (["Python", "SQL"], ["ChatGPT"])


def test_skill_edit_removes_adds_and_normalizes(labels):
    at = _start("skills")
    _click(at, "edit_skills_1")

    at.multiselect(key="pick_1").unselect("SQL").select("Power BI")
    at.multiselect(key="extra_1").select("docker").select("  Polars ")
    _click(at, "save_1")

    record = _saved(labels, "skills")[1]
    assert record["decision"] == "edited"
    assert record["skills"] == ["Docker", "Power BI", "Python"]
    assert record["extra_skills"] == ["ChatGPT", "Polars"]
    assert app.merged_labels("dev", "skills", labels)[0]["reviewed"] is True
    assert at.session_state["current_skills"] == 2


def test_skill_edit_with_a_long_extra_name_is_not_saved(labels):
    at = _start("skills")
    _click(at, "edit_skills_1")

    at.multiselect(key="extra_1").select("x" * 41)
    _click(at, "save_1")

    assert "tối đa 40" in at.error[0].value
    assert _saved(labels, "skills") == {}


def test_posting_text_is_escaped(labels):
    at = _start("skills")

    page = _page(at)

    assert "<script>" not in page and "<img" not in page and "<b>số" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "0912345678" not in page
    assert all("alert(1)" not in element.value for element in at.markdown)


def test_highlight_marks_only_draft_names_as_whole_words():
    text = "Excellent; excel; R&D; C++ và C; Golang, go-live, Go; Ai cũng được; AI <b>"

    marked, found = app.highlight(text, ["Excel", "R", "C", "Go", "AI"])

    assert found == {"Excel", "C", "Go", "AI"}
    assert marked.count("<mark>") == 4
    assert "<mark>excel</mark>" in marked and "&lt;b&gt;" in marked
    assert "Python" not in app.highlight("Python", ["SQL"])[1]


def test_next_item_wraps_and_follows_the_filter():
    reviews = {2: {"decision": "skipped"}, 3: {"decision": "edited"}}

    assert app.next_id([1, 2, 3, 4], reviews, "unseen", after=4) == 1
    assert app.next_id([1, 2, 3, 4], reviews, "unseen", after=1) == 4
    assert app.next_id([1, 2, 3, 4], reviews, "edited") == 3
    assert app.next_id([1], {}, "all", after=1) is None
    assert app.start_id([2, 3], reviews) == 2


def test_saving_from_two_places_loses_nothing(labels):
    def save(identifier: int) -> None:
        record = {"id": identifier, "decision": "skipped", "role": None}
        app.save_review("dev", "roles", record, labels)

    threads = [threading.Thread(target=save, args=(i,)) for i in range(12)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(_saved(labels, "roles")) == list(range(12))


def test_a_second_tab_does_not_overwrite_the_first(labels):
    one, two = _start(), _start()

    _click(one, "ok_roles_1")
    _click(two, "skip_roles_1")
    _click(two, "ok_roles_2")

    saved = _saved(labels, "roles")
    assert sorted(saved) == [1, 2]
    assert saved[1]["decision"] == "skipped"


def test_a_lock_left_by_a_killed_process_is_cleared(labels, monkeypatch):
    monkeypatch.setattr(app, "LOCK_STALE_SECONDS", 0.0)
    (labels / "dev" / "roles.reviewed.jsonl.lock").write_text("", encoding="utf-8")

    app.save_review("dev", "roles", {"id": 1, "decision": "skipped", "role": None}, labels)

    assert 1 in _saved(labels, "roles")


def test_missing_raw_file_says_how_to_get_it(labels, monkeypatch):
    monkeypatch.setenv("VNJOBS_RAW_FILE", str(labels / "no.parquet"))

    at = _start()

    assert "uv run vnjobs ingest" in at.error[0].value


def test_damaged_raw_file_is_reported(labels, monkeypatch):
    broken = labels / "broken.parquet"
    broken.write_bytes(b"not parquet")
    monkeypatch.setenv("VNJOBS_RAW_FILE", str(broken))

    assert "Không đọc được" in _start().error[0].value


def test_missing_label_file_is_reported(labels):
    (labels / "dev" / "roles.jsonl").unlink()

    assert "Thiếu file nhãn" in _start().error[0].value


@pytest.mark.parametrize(
    ("name", "line"),
    [
        ("roles.jsonl", "{not json"),
        ("roles.reviewed.jsonl", '{"id": 1, "decision": "maybe"}'),
    ],
)
def test_damaged_label_file_is_reported_and_left_alone(labels, name, line):
    path = labels / "dev" / name
    path.write_text(line + "\n", encoding="utf-8")

    at = _start()

    assert "hỏng ở dòng 1" in at.error[0].value
    assert path.read_text(encoding="utf-8") == line + "\n"


def test_unknown_split_is_refused(labels, monkeypatch):
    monkeypatch.setenv("VNJOBS_LABEL_SPLIT", "train")

    assert "dev hoặc test" in _start().error[0].value
