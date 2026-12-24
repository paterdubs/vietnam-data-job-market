"""Review the draft labels of roles and skills, one item at a time.

    uv run streamlit run tools/label_app.py --server.port 8503 \
        --server.address localhost --browser.gatherUsageStats false

The draft files are never changed. Decisions go to ``<task>.reviewed.jsonl`` next to them and
``merged_labels`` joins the two. ``VNJOBS_LABELS_DIR``, ``VNJOBS_LABEL_SPLIT`` and
``VNJOBS_RAW_FILE`` point the app at other data; by default it opens the test split.
"""

import html
import json
import os
import re
import time
import unicodedata
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import streamlit as st

from vnjobs import config
from vnjobs.evaluate import sample

TASK_NAMES = {"roles": "Vị trí", "skills": "Kỹ năng"}
LABEL_KEYS = {"roles": ("role",), "skills": ("skills", "extra_skills")}
DECISIONS = ("accepted", "edited", "skipped")
DECISION_NAMES = {"accepted": "đúng", "edited": "đã sửa", "skipped": "bỏ qua"}
FILTERS = {"unseen": "Chưa duyệt", "skipped": "Đã bỏ qua", "edited": "Đã sửa", "all": "Tất cả"}
MAX_EXTRA_LENGTH = 40
CASE_SENSITIVE_NAMES = {"AI"}  # "ai" is a common Vietnamese word.
LOCK_WAIT_SECONDS = 8.0
LOCK_STALE_SECONDS = 5.0
CONTENT_HEIGHT = 480


class LabelError(Exception):
    """A problem the reviewer can act on; the message is shown as it is."""


class Settings(NamedTuple):
    root: Path
    split: str
    raw_file: Path


def settings() -> Settings:
    root = os.environ.get("VNJOBS_LABELS_DIR", "").strip()
    split = os.environ.get("VNJOBS_LABEL_SPLIT", "").strip() or "test"
    raw = os.environ.get("VNJOBS_RAW_FILE", "").strip()
    if split not in sample.SPLITS:
        raise LabelError(f"VNJOBS_LABEL_SPLIT phải là dev hoặc test, đang là {split!r}.")
    return Settings(
        Path(root) if root else sample.LABELS_DIR,
        split,
        Path(raw) if raw else config.RAW_DIR / config.POSTINGS_FILE.filename,
    )


# Files


def reviewed_path(split: str, task: str, root: Path) -> Path:
    return sample.labels_path(split, task, root).with_name(f"{task}.reviewed.jsonl")


def _retry(action: Callable):
    """Windows refuses to replace or open a file for a moment while another tab uses it."""
    for attempt in range(20):
        try:
            return action()
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.05)


def _valid_label(task: str, row: Mapping) -> bool:
    if task == "roles":
        return row.get("role") in sample.ROLES
    return all(
        isinstance(row.get(key), list) and all(isinstance(name, str) for name in row[key])
        for key in LABEL_KEYS[task]
    )


def _read_rows(path: Path, is_valid: Callable[[Mapping], bool]) -> list[dict]:
    try:
        lines = _retry(lambda: path.read_text(encoding="utf-8")).splitlines()
    except UnicodeDecodeError as error:
        raise LabelError(f"File {path} không phải UTF-8. Khôi phục file từ Git.") from error
    rows = []
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            row = None
        if not (isinstance(row, dict) and isinstance(row.get("id"), int) and is_valid(row)):
            raise LabelError(
                f"File {path} hỏng ở dòng {number}. Sửa hoặc xoá dòng đó (hoặc khôi phục "
                "từ Git) rồi tải lại trang. Chưa có gì bị ghi đè."
            )
        rows.append(row)
    return rows


def read_drafts(split: str, task: str, root: Path) -> list[dict]:
    path = sample.labels_path(split, task, root)
    if not path.is_file():
        raise LabelError(f"Thiếu file nhãn {path}. Khôi phục thư mục data/labels từ Git.")
    rows = _read_rows(path, lambda row: _valid_label(task, row))
    if not rows:
        raise LabelError(f"File nhãn {path} không có mục nào. Khôi phục file từ Git.")
    return rows


def read_reviews(split: str, task: str, root: Path) -> dict[int, dict]:
    path = reviewed_path(split, task, root)
    if not path.is_file():
        return {}

    def is_valid(row: Mapping) -> bool:
        decision = row.get("decision")
        return decision in DECISIONS and (decision == "skipped" or _valid_label(task, row))

    return {row["id"]: row for row in _read_rows(path, is_valid)}


@contextmanager
def _locked(path: Path) -> Iterator[None]:
    """One writer at a time, also across browser tabs and server processes."""
    lock = path.with_name(f"{path.name}.lock")
    deadline = time.monotonic() + LOCK_WAIT_SECONDS
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except (FileExistsError, PermissionError) as error:
            if time.monotonic() > deadline:
                raise LabelError(f"Không ghi được. Xoá file {lock} rồi thử lại.") from error
            try:
                if time.time() - lock.stat().st_mtime > LOCK_STALE_SECONDS:
                    lock.unlink(missing_ok=True)  # left behind by a killed process
            except OSError:
                pass  # released between the two calls
            time.sleep(0.02)
    try:
        yield
    finally:
        _retry(lambda: lock.unlink(missing_ok=True))


def save_review(split: str, task: str, record: Mapping, root: Path) -> None:
    """Add or replace one decision, keeping what other tabs saved in the meantime."""
    path = reviewed_path(split, task, root)
    try:
        with _locked(path):
            rows = {**read_reviews(split, task, root), record["id"]: dict(record)}
            temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
            with temporary.open("w", encoding="utf-8", newline="\n") as handle:
                for identifier in sorted(rows):
                    handle.write(json.dumps(rows[identifier], ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            _retry(lambda: temporary.replace(path))
    except OSError as error:
        raise LabelError(f"Không ghi được {path}: {error}") from error


def merged_labels(split: str, task: str, root: Path = sample.LABELS_DIR) -> list[dict]:
    """The draft rows with every reviewed label applied; skipped items stay drafts."""
    reviews = read_reviews(split, task, root)
    merged = []
    for draft in read_drafts(split, task, root):
        record = reviews.get(draft["id"])
        if record is None or record["decision"] == "skipped":
            merged.append(dict(draft))
            continue
        label = {key: record[key] for key in LABEL_KEYS[task]}
        merged.append({**draft, **label, "reviewed": True})
    return merged


# Decisions and navigation


def make_record(
    task: str,
    draft: Mapping,
    label: Mapping | None,
    previous: Mapping | None,
    blind: bool,
    first_choice: str | None = None,
) -> dict:
    """``label`` is None for a skip. Accepted or edited follows from comparing with the draft."""
    if label is None:
        decision = "skipped"
    else:
        same = all(label[key] == draft[key] for key in LABEL_KEYS[task])
        decision = "accepted" if same else "edited"
    record = {"id": draft["id"], "decision": decision}
    record.update({key: None if label is None else label[key] for key in LABEL_KEYS[task]})
    if task == "roles":
        # How the item was first seen matters; revising it later does not make it blind again.
        if previous is not None and not is_still_blind(previous):
            blind = previous.get("blind", False)
            first_choice = previous.get("first_choice")
        record.update(blind=blind, first_choice=first_choice)
    record["reviewed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    return record


def is_still_blind(record: Mapping | None) -> bool:
    """Whether the draft of a role has not been shown for this item yet."""
    if record is None:
        return True
    return bool(
        record["decision"] == "skipped"
        and record.get("blind")
        and record.get("first_choice") is None
    )


def matches(chosen: str, record: Mapping | None) -> bool:
    if chosen == "all":
        return True
    if chosen == "unseen":
        return record is None
    return record is not None and record["decision"] == chosen


def next_id(
    ids: Sequence[int], reviews: Mapping[int, Mapping], chosen: str, after: int | None = None
) -> int | None:
    """The next item matching the filter, wrapping around; never ``after`` itself."""
    start = ids.index(after) + 1 if after in ids else 0
    for identifier in (*ids[start:], *ids[:start]):
        if identifier != after and matches(chosen, reviews.get(identifier)):
            return identifier
    return None


def start_id(ids: Sequence[int], reviews: Mapping[int, Mapping]) -> int | None:
    first_unseen = next_id(ids, reviews, "unseen")
    return first_unseen if first_unseen is not None else next_id(ids, reviews, "skipped")


def count_decisions(ids: Sequence[int], reviews: Mapping[int, Mapping]) -> dict[str, int]:
    counts = dict.fromkeys((*DECISIONS, "unseen"), 0)
    for identifier in ids:
        record = reviews.get(identifier)
        counts[record["decision"] if record else "unseen"] += 1
    return counts


def clean_skills(picked: Iterable[str], extras: Iterable[str]) -> dict[str, list[str]]:
    """Sorted and unique; a typed name that is on the list moves to the listed skills."""
    canonical = {name.lower(): name for name in sample.SKILLS}
    skills = set(picked)
    others: dict[str, str] = {}
    for typed in extras:
        name = " ".join(typed.split())
        if name.lower() in canonical:
            skills.add(canonical[name.lower()])
        elif len(name) > MAX_EXTRA_LENGTH:
            raise LabelError(f"Tên kỹ năng tối đa {MAX_EXTRA_LENGTH} ký tự. Chưa lưu.")
        elif name:
            others.setdefault(name.lower(), name)
    return {"skills": sorted(skills), "extra_skills": sorted(others.values())}


# Display


def _name_pattern(name: str) -> re.Pattern[str]:
    flags = 0 if len(name) <= 2 or name in CASE_SENSITIVE_NAMES else re.IGNORECASE
    before = "" if name.startswith(".") else r"(?<!\w)"
    return re.compile(rf"{before}{re.escape(name)}(?![\w+#&])", flags)


def highlight(text: str, names: Iterable[str]) -> tuple[str, set[str]]:
    """Escape ``text`` and mark literal mentions of ``names``; also return the names seen.

    Only names already in the draft are searched, so that nothing new gets suggested.
    """
    text = unicodedata.normalize("NFC", text)
    spans: list[tuple[int, int]] = []
    found: set[str] = set()
    for name in names:
        for match in _name_pattern(name).finditer(text):
            spans.append(match.span())
            found.add(name)
    pieces: list[str] = []
    end = 0
    for start, stop in sorted(spans, key=lambda span: (span[0], -span[1])):
        if start < end:
            continue
        pieces.append(html.escape(text[end:start]))
        pieces.append(f"<mark>{html.escape(text[start:stop])}</mark>")
        end = stop
    pieces.append(html.escape(text[end:]))
    return "".join(pieces), found


STYLE = """<style>
.stMainBlockContainer{padding-top:3.5rem}
.lb-title{font-size:1.7rem;font-weight:600;line-height:1.35;overflow-wrap:anywhere;margin:0}
.lb-small{font-size:1rem;opacity:.8;overflow-wrap:anywhere;margin:0}
.lb-text{font-size:1.05rem;line-height:1.65;white-space:pre-wrap;overflow-wrap:anywhere}
.lb-text mark{background:rgba(255,183,0,.38);color:inherit;border-bottom:2px solid #d18b00}
.lb-head{font-size:1.05rem;font-weight:700;margin:.2rem 0 .4rem}
.lb-chips{display:flex;flex-wrap:wrap;gap:.4rem}
.lb-chip{border:1px solid rgba(128,128,128,.7);border-radius:.4rem;padding:.1rem .55rem;
  font-size:1.05rem}
.lb-extra{border-style:dashed}
</style>"""

ROLE_RULES = """
Chỉ dựa vào **tiêu đề**. Ghép nhiều nghề Data/AI thì lấy nghề đứng trước:

**DBA > Data Engineer > Data Scientist > AI/ML Engineer > BI > Data Analyst**

- "Quản trị dữ liệu" nói chung không phải DBA.
- "Data Scientist / Machine Learning" là Data Scientist.
- Chức danh AI chung ("Chuyên viên AI", "Triển khai AI") là AI/ML Engineer.
- Power BI, Tableau là chức danh thì BI; chỉ là công cụ, yêu cầu thì không đổi vị trí.
- Business Analyst, phân tích tài chính, nhập liệu, giảng dạy, bán hàng là Khác.
- Ghép với nghề ngoài Data ("Business Analyst kiêm BI") thì lấy nghề Data.
- Thực tập, fresher, trưởng nhóm không đổi vị trí.
"""

SKILL_RULES = """
Kỹ năng cứng mà **mô tả hoặc yêu cầu** nói cần biết hoặc sẽ dùng. Không lấy từ tiêu đề,
quyền lợi, giới thiệu công ty.

- "Ưu tiên", "là lợi thế", "A hoặc B": tính. "Không yêu cầu X": không tính.
- Chung chung ("cloud", "công cụ BI", "cơ sở dữ liệu") hay ngành học: không tính.
- `SQL Server`, `MySQL`, `PostgreSQL`: không thêm `SQL`. `C/C++` là `C` và `C++`.
- Spring Boot là `Spring`; GitHub là `Git`; S3, EC2 là `AWS`; `DWH` là `Data Warehouse`.
- "Excellent" không phải Excel; "R&D", "hạng C", "Go-live" không phải R, C, Go.
- Công cụ thuộc 10 nhóm nhưng ngoài danh sách (ChatGPT, thư viện lạ): ghi ngoài danh sách.
- Không ghi: đồ hoạ, CAD, ERP, CRM, IDE, thuật toán, khái niệm (OOP, Agile), kỹ năng mềm.
"""

HELP = """
Mỗi mục: **Đúng** (nhãn đang hiện là đúng), **Sửa** hoặc **Bỏ qua** (chưa chắc, để sau).
Mỗi quyết định được lưu ngay, tắt lúc nào cũng được. Phím tắt ghi trên từng nút. Khi con trỏ
đang ở ô chọn kỹ năng thì phím tắt không chạy: bấm nút, hoặc Tab tới nút rồi Enter.

Với **Vị trí**, chế độ *Tự chọn trước* giấu nhãn sơ bộ: bấm 1–7 theo ý bạn, chỉ khi khác nhãn
sơ bộ mới phải quyết định thêm. Nên để bật để khỏi gật theo.
"""


def _show(markup: str) -> None:
    st.html(STYLE + markup)


@st.cache_resource(show_spinner="Đang đọc nội dung tin (chỉ lần đầu)...", max_entries=2)
def cached_content(raw_file: str, ids: tuple[int, ...]) -> dict[int, dict[str, str]]:
    return sample.load_content(ids, raw_file=Path(raw_file))


def load_postings(current: Settings) -> dict[int, dict[str, str]]:
    """All sampled postings of both tasks in one pass over the large raw file."""
    if not current.raw_file.is_file():
        raise LabelError(
            f"Thiếu {current.raw_file}. Chạy `uv run vnjobs ingest` rồi tải lại trang."
        )
    ids: set[int] = set()
    for task in TASK_NAMES:
        if sample.labels_path(current.split, task, current.root).is_file():
            ids.update(row["id"] for row in read_drafts(current.split, task, current.root))
    try:
        return cached_content(str(current.raw_file), tuple(sorted(ids)))
    except Exception as error:  # duckdb raises several unrelated types for a damaged file
        raise LabelError(
            f"Không đọc được {current.raw_file} ({type(error).__name__}: {error}). "
            "Chạy `uv run vnjobs ingest` rồi tải lại trang."
        ) from error


# Callbacks. Buttons carry the item id in their key and arguments, so a key pressed twice
# cannot decide an item that has not been shown yet.


def _go(task: str, target: int | None, remember: int | None = None) -> None:
    if remember is not None:
        st.session_state[f"history_{task}"] = [*st.session_state[f"history_{task}"], remember]
    st.session_state[f"current_{task}"] = target
    st.session_state["editing"] = None


def _back(task: str, ids: Sequence[int]) -> None:
    history = st.session_state[f"history_{task}"]
    current = st.session_state[f"current_{task}"]
    if history:
        st.session_state[f"history_{task}"] = history[:-1]
        _go(task, history[-1])
    else:
        position = ids.index(current) if current in ids else len(ids)
        _go(task, ids[max(position - 1, 0)])


def _decide(task: str, item: int, label: Mapping | None, first_choice: str | None = None) -> None:
    current = settings()
    try:
        drafts = {row["id"]: row for row in read_drafts(current.split, task, current.root)}
        previous = read_reviews(current.split, task, current.root).get(item)
        pending = st.session_state["pending"].get(item)
        blind = bool(st.session_state["blind"])
        record = make_record(task, drafts[item], label, previous, blind, first_choice or pending)
        save_review(current.split, task, record, current.root)
        reviews = read_reviews(current.split, task, current.root)
    except LabelError as error:
        st.session_state["error"] = str(error)
        return
    st.session_state["saved"] = DECISION_NAMES[record["decision"]]
    st.session_state["pending"] = {
        key: value for key, value in st.session_state["pending"].items() if key != item
    }
    _go(task, next_id(list(drafts), reviews, st.session_state["filter"], item), remember=item)


def _pick_blind(item: int, choice: str, draft: str) -> None:
    if choice == draft:
        _decide("roles", item, {"role": choice}, first_choice=choice)
    else:
        st.session_state["pending"] = {**st.session_state["pending"], item: choice}


def _save_skills(item: int) -> None:
    try:
        label = clean_skills(st.session_state[f"pick_{item}"], st.session_state[f"extra_{item}"])
    except LabelError as error:
        st.session_state["error"] = str(error)
        return
    _decide("skills", item, label)


def _set_editing(item: int | None) -> None:
    st.session_state["editing"] = item


def _filter_changed() -> None:
    current = settings()
    chosen = st.session_state["filter"]
    for task in TASK_NAMES:
        try:
            ids = [row["id"] for row in read_drafts(current.split, task, current.root)]
            reviews = read_reviews(current.split, task, current.root)
        except LabelError:
            continue  # reported when that task is shown
        item = st.session_state.get(f"current_{task}")
        if item is None or not matches(chosen, reviews.get(item)):
            _go(task, next_id(ids, reviews, chosen))


# Screens


def _button(label: str, key: str, shortcut: str | None, on_click: Callable, *args, **kwargs):
    st.button(label, key=key, shortcut=shortcut, on_click=on_click, args=args, **kwargs)


def _role_buttons(item: int, on_click: Callable, arguments: Callable[[str], tuple]) -> None:
    with st.container(horizontal=True):
        for number, role in enumerate(sample.ROLES, start=1):
            _button(role, f"role_{number}_{item}", str(number), on_click, *arguments(role))


def role_screen(draft: Mapping, record: Mapping | None, title: str) -> None:
    item, role = draft["id"], draft["role"]
    _show(f'<p class="lb-title">{html.escape(title) or "(tiêu đề trống)"}</p>')
    choice = st.session_state["pending"].get(item)
    if choice is not None:
        st.markdown(f"Bạn chọn **{choice}**, nhãn sơ bộ là **{role}**.")
        with st.container(horizontal=True):
            _button(
                "Giữ lựa chọn của tôi",
                f"keep_{item}",
                "G",
                _decide,
                "roles",
                item,
                {"role": choice},
                type="primary",
            )
            _button("Theo nhãn sơ bộ", f"draft_{item}", "N", _decide, "roles", item, {"role": role})
            _button("Bỏ qua", f"skip_roles_{item}", "B", _decide, "roles", item, None)
    elif st.session_state["blind"] and is_still_blind(record):
        st.markdown("Theo bạn đây là vị trí nào?")
        _role_buttons(item, _pick_blind, lambda picked: (item, picked, role))
        _button("Bỏ qua", f"skip_roles_{item}", "B", _decide, "roles", item, None)
    else:
        # "Đúng" confirms what is on screen, so revisiting an edit cannot silently undo it.
        kept = record["role"] if record and record["decision"] != "skipped" else role
        if kept == role:
            st.markdown(f"Nhãn sơ bộ: **{role}**")
        else:
            st.markdown(f"Bạn đã sửa thành **{kept}** (nhãn sơ bộ: {role}).")
        with st.container(horizontal=True):
            _button(
                "Đúng",
                f"ok_roles_{item}",
                "D",
                _decide,
                "roles",
                item,
                {"role": kept},
                type="primary",
            )
            _button("Sửa", f"edit_roles_{item}", "S", _set_editing, item)
            _button("Bỏ qua", f"skip_roles_{item}", "B", _decide, "roles", item, None)
        if st.session_state["editing"] == item:
            st.markdown("Chọn vị trí đúng (bấm là lưu):")
            _role_buttons(item, _decide, lambda picked: ("roles", item, {"role": picked}))


def _chips(title: str, label: Mapping) -> str:
    chips = [f'<span class="lb-chip">{html.escape(name)}</span>' for name in label["skills"]]
    chips += [
        f'<span class="lb-chip lb-extra">{html.escape(name)} (ngoài danh sách)</span>'
        for name in label["extra_skills"]
    ]
    body = "".join(chips) or '<span class="lb-small">Không có kỹ năng nào.</span>'
    return f'<p class="lb-head">{title}</p><div class="lb-chips">{body}</div>'


def _skill_editor(item: int, start: Mapping) -> None:
    st.multiselect(
        "Kỹ năng trong danh sách (bấm × để bỏ, gõ để thêm)",
        options=sample.SKILLS,
        default=[name for name in start["skills"] if name in sample.SKILLS],
        key=f"pick_{item}",
        placeholder="Gõ tên kỹ năng",
    )
    st.multiselect(
        "Ngoài danh sách (gõ tên rồi Enter)",
        options=start["extra_skills"],
        default=start["extra_skills"],
        accept_new_options=True,
        key=f"extra_{item}",
        placeholder="Ví dụ: ChatGPT",
    )
    with st.container(horizontal=True):
        _button("Lưu bản sửa", f"save_{item}", "L", _save_skills, item, type="primary")
        _button("Huỷ", f"cancel_{item}", "H", _set_editing, None)


def skill_screen(draft: Mapping, record: Mapping | None, posting: Mapping[str, str]) -> None:
    item = draft["id"]
    decided = record is not None and record["decision"] != "skipped"
    shown = record if decided else draft
    names = [*shown["skills"], *shown["extra_skills"]]
    description, found_first = highlight(posting["job_description"], names)
    requirements, found_second = highlight(posting["requirements"], names)
    side, text = st.columns([2, 3], gap="medium")
    with side:
        _show(_chips("Nhãn đã lưu" if decided else "Nhãn sơ bộ", shown))
        missing = [name for name in names if name not in found_first | found_second]
        if missing:
            st.caption("Không thấy đúng tên trong văn bản, kiểm kỹ: " + ", ".join(missing))
        st.caption("Chỉ tô nhãn đang có. Đọc cả phần chưa tô để tìm kỹ năng sót.")
        if st.session_state["editing"] == item:
            _skill_editor(item, shown)
        else:
            with st.container(horizontal=True):
                _button(
                    "Đúng",
                    f"ok_skills_{item}",
                    "D",
                    _decide,
                    "skills",
                    item,
                    {key: shown[key] for key in LABEL_KEYS["skills"]},
                    type="primary",
                )
                _button("Sửa", f"edit_skills_{item}", "S", _set_editing, item)
                _button("Bỏ qua", f"skip_skills_{item}", "B", _decide, "skills", item, None)
    with text:
        _show(
            f'<p class="lb-small">Tiêu đề (không lấy kỹ năng từ đây): '
            f"{html.escape(posting['job_title'])}</p>"
        )
        # A new key per item makes the box start at the top again.
        with st.container(height=CONTENT_HEIGHT, border=True, key=f"text_{item}"):
            empty = "(trống)"
            _show(
                f'<p class="lb-head">Mô tả công việc</p><div class="lb-text">'
                f"{description or empty}</div>"
                f'<p class="lb-head">Yêu cầu</p><div class="lb-text">{requirements or empty}</div>'
            )


def done_screen(task: str, chosen: str, counts: Mapping[str, int], ids: Sequence[int]) -> None:
    summary = (
        f"Đúng {counts['accepted']} · Sửa {counts['edited']} · Bỏ qua {counts['skipped']} · "
        f"Chưa duyệt {counts['unseen']}"
    )
    if counts["unseen"] == 0 and counts["skipped"] == 0:
        st.success(f"Xong bài {TASK_NAMES[task]}: đã duyệt cả {len(ids)} mục. {summary}.")
        st.markdown("Muốn sửa lại, chọn lọc **Tất cả** hoặc **Đã sửa**.")
        return
    st.info(f"Không còn mục nào trong lọc “{FILTERS[chosen]}”. {summary}.")
    if counts["unseen"] == 0:
        st.markdown(f"Còn {counts['skipped']} mục bỏ qua: chọn lọc **Đã bỏ qua** để làm nốt.")


def _start_state() -> None:
    defaults = {"editing": None, "pending": {}, "task": "roles", "filter": "unseen", "blind": True}
    for key, value in defaults.items():
        # Re-assigning keeps widget values alive while their widget is not on screen.
        st.session_state[key] = st.session_state.get(key, value)


def review(current: Settings) -> None:
    drafts, reviews, problems = {}, {}, {}
    for task in TASK_NAMES:
        try:
            drafts[task] = read_drafts(current.split, task, current.root)
            reviews[task] = read_reviews(current.split, task, current.root)
        except LabelError as error:
            problems[task] = str(error)
    for task, column in zip(TASK_NAMES, st.columns(2), strict=True):
        if task in problems:
            column.markdown(f"{TASK_NAMES[task]}: lỗi file, xem khi chọn bài này.")
            continue
        ids = [row["id"] for row in drafts[task]]
        counts = count_decisions(ids, reviews[task])
        done = counts["accepted"] + counts["edited"]
        column.progress(
            done / len(ids),
            text=f"{TASK_NAMES[task]}: {done}/{len(ids)} đã duyệt · {counts['skipped']} bỏ qua",
        )

    with st.container(horizontal=True, vertical_alignment="bottom"):
        task = st.segmented_control(
            "Bài toán", list(TASK_NAMES), key="task", required=True, format_func=TASK_NAMES.get
        )
        chosen = st.segmented_control(
            "Lọc",
            list(FILTERS),
            key="filter",
            required=True,
            format_func=FILTERS.get,
            on_change=_filter_changed,
        )
        if task == "roles":
            st.toggle("Tự chọn trước", key="blind")
    first_visit = not any(reviews.values())
    with st.expander("Cách dùng", expanded=first_visit):
        st.markdown(HELP)
    if task in problems:
        st.error(problems[task])
        return
    if "error" in st.session_state:
        st.error(st.session_state.pop("error"))

    ids = [row["id"] for row in drafts[task]]
    st.session_state.setdefault(f"history_{task}", [])
    if f"current_{task}" not in st.session_state:
        st.session_state[f"current_{task}"] = start_id(ids, reviews[task])
    item = st.session_state[f"current_{task}"]
    if item not in ids:
        done_screen(task, chosen, count_decisions(ids, reviews[task]), ids)
        if st.session_state[f"history_{task}"]:
            _button("Quay lại", "prev", "Q", _back, task, ids)
        return

    record = reviews[task].get(item)
    status = DECISION_NAMES[record["decision"]] if record else "chưa duyệt"
    saved = st.session_state.pop("saved", None)
    st.caption(
        f"Mục {ids.index(item) + 1}/{len(ids)} · {status}"
        + (f" · mục vừa rồi đã lưu: {saved}" if saved else "")
    )
    postings = load_postings(current)
    draft = drafts[task][ids.index(item)]
    if task == "roles":
        role_screen(draft, record, postings[item]["job_title"])
    else:
        skill_screen(draft, record, postings[item])
    following = next_id(ids, reviews[task], chosen, item)
    with st.container(horizontal=True):
        _button(
            "Quay lại",
            "prev",
            "Q",
            _back,
            task,
            ids,
            disabled=not st.session_state[f"history_{task}"] and ids.index(item) == 0,
        )
        _button("Xem mục tiếp", "next", "T", _go, task, following, item, disabled=following is None)
    with st.expander("Quy tắc gán nhãn", expanded=task == "roles"):
        st.markdown(ROLE_RULES if task == "roles" else SKILL_RULES)
        if task == "skills":
            st.markdown(
                "\n".join(
                    f"- {group}: {', '.join(names)}" for group, names in sample.SKILL_GROUPS.items()
                )
            )


def main() -> None:
    st.set_page_config(page_title="Duyệt nhãn", layout="wide")
    _start_state()
    try:
        current = settings()
        split_name = "tập kiểm tra" if current.split == "test" else "tập phát triển"
        st.markdown(f"#### Duyệt nhãn · {split_name}")
        if st.get_option("server.address") not in ("localhost", "127.0.0.1"):
            st.warning(
                "Máy khác trong mạng có thể mở app này. Chạy lại kèm `--server.address localhost`."
            )
        review(current)
    except LabelError as error:
        st.error(str(error))


if __name__ == "__main__":
    main()
