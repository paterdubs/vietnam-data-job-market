"""Figures and comparisons that pages and reports build into sentences."""

from __future__ import annotations

import json

import checks as c
import pandas as pd
from common import PUBLISHED, RESULTS, ROOT, D

OVERVIEW = "web trang 1 (app/app_pages/overview.py, one_year)"


def per_10k(frame: pd.DataFrame, year: int) -> float:
    return 10_000 * float(frame.loc[frame["year"] == year, "data_ai"].mean())


def sentences() -> None:
    summary = json.loads((PUBLISHED / "skills_premium_summary.json").read_text(encoding="utf-8"))
    title = [
        summary[key]
        for key in (
            "raw_interval_excludes_zero",
            "controlled_interval_excludes_zero",
            "significant_after_adjustment",
        )
    ]
    c.add(
        "W.skills.title",
        "web trang 3 (skills.py, pay): tiêu đề biểu đồ",
        "30 kỹ năng; so công bằng còn 2; trừ việc thử nhiều kỹ năng còn 0",
        "30; 2; 0",
        "; ".join(str(x) for x in title),
        "±0",
        c.MATCH if title == [30, 2, 0] else c.DIFF,
    )
    pooled = per_10k(D.p, 2025) / per_10k(D.p, 2022)
    one = D.p[D.p["grp"] == "A"]
    within = per_10k(one, 2025) / per_10k(one, 2022)
    c.nums(
        "W.fresher.boom",
        "reports/fresher_data_2026.md §5: 'Gộp nguồn cho mức tăng lớn hơn nhiều' (số lần)",
        "Mức tăng khi gộp nguồn và khi chỉ xét nhóm A",
        ["3,8", "1,7"],
        [pooled, within],
    )
    report = (ROOT / "reports/fresher_data_2026.md").read_text(encoding="utf-8")
    page = (ROOT / "app/app_pages/roles.py").read_text(encoding="utf-8")
    wrong = "web chỉ đếm nội dung" in report and "tính cả tiêu đề và loại việc" in page
    c.add(
        "W.fresher.webcount",
        "reports/fresher_data_2026.md §3",
        "'cách đếm (gồm tiêu đề, loại việc; web chỉ đếm nội dung)'",
        "web chỉ đếm nội dung",
        "trang Nghề đếm cả tiêu đề và loại việc" if wrong else "không còn mâu thuẫn",
        "câu chữ",
        c.DIFF if wrong else c.MATCH,
        "chỉ trang 1 đếm riêng nội dung",
    )
    broken = "\\n" in (ROOT / "reports/source_shift.md").read_text(encoding="utf-8")
    c.add(
        "W.shift.newline",
        "reports/source_shift.md, dòng ghi chú bootstrap",
        "Ký tự xuống dòng bị ghi thành chữ",
        "đoạn văn bình thường",
        "còn chuỗi \\n\\n trong văn bản" if broken else "không còn",
        "định dạng",
        c.DIFF if broken else c.MATCH,
    )
    profiles = pd.read_csv(RESULTS / "roadmap_stability.csv")["profile"].nunique()
    c.num("W.road.profiles", "web trang 4", "'5 hồ sơ mẫu'", "5", profiles)
    sizes = json.loads((RESULTS / "eval_test.json").read_text(encoding="utf-8"))
    c.skipped(
        "W.trust.sizes",
        "web trang 6",
        "'tập kiểm tra 100–150 mục mỗi việc'",
        "100–150",
        f"chỉ đối chiếu eval_test.json ({len(sizes)} khóa); tập kiểm tra bị khóa",
    )
    c.skipped(
        "S82.quick",
        "docs/SYSTEM_DESIGN.md §8.2",
        "Thử nhanh VietJobs: MAE 5,67 và 4,08",
        "5,67; 4,08",
        "thử nghiệm sơ bộ không có mô tả cách chia",
    )


def note_against_source() -> None:
    """A note must round its own result file correctly."""
    entry = pd.read_csv(RESULTS / "b_b3_entry_changes.csv")
    row = entry[(entry["scenario"] == "drop_top_1pct") & (entry["measure"] == "full")].iloc[0]
    c.num(
        "W.note.top1",
        "reports/results/notes_market.md B3 (so với b_b3_entry_changes.csv)",
        "Bỏ 1% công ty lớn, tỷ lệ người mới 2025 (%)",
        "13,5",
        100 * row["value_2025"],
    )
    place = pd.read_csv(RESULTS / "b_b4_province_changes.csv")
    row = place[
        (place["scenario"] == "all")
        & (place["denominator"] == "known_place")
        & (place["province"] == "TP. Hồ Chí Minh + Hà Nội")
    ].iloc[0]
    c.num(
        "W.note.cities",
        "reports/results/notes_market.md B4 (so với b_b4_province_changes.csv)",
        "Thay đổi phần hai thành phố, bỏ tin không rõ tỉnh (điểm %)",
        "−1,7",
        100 * row["difference"],
    )


def claims() -> None:
    note_against_source()
    sentences()
