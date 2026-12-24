"""The manifest, the README and the licence of the published folder."""

import json
from pathlib import Path

import pyarrow.parquet as pq

from vnjobs import config
from vnjobs.export import checks, tables
from vnjobs.salary_model import settings


def _column_help(columns) -> dict[str, str]:
    return {column: tables.COLUMN_HELP[column] for column in columns}


def _json(folder: Path, name: str) -> dict:
    return json.loads((folder / name).read_text(encoding="utf-8"))


def _entries(folder: Path) -> list[dict]:
    """One manifest entry per file, in a fixed order."""
    entries = []
    for table in tables.TABLES:
        columns = _column_help(table.kinds)
        entries.append(
            {
                "file": table.name,
                "pages": table.pages,
                "rows": len(checks.read_csv(folder / table.name)),
                "one_row_is": table.row,
                "source": f"reports/results/{table.source}",
                "period": table.period,
                "columns": columns,
            }
        )
    for name, row, source, columns in (
        (
            tables.POSTINGS_FILE,
            "một tin Data/AI 2025-2026",
            "mart fact_postings, bridge_posting_skill",
            tables.POSTINGS_SCHEMA.names,
        ),
        (tables.CATALOG_FILE, "một kỹ năng trong danh mục", "mart dim_skill", tables.CATALOG_KINDS),
    ):
        rows = (
            pq.read_metadata(folder / name).num_rows
            if name == tables.POSTINGS_FILE
            else len(checks.read_csv(folder / name))
        )
        entries.append(
            {
                "file": name,
                "pages": "4" if name == tables.POSTINGS_FILE else "3, 4",
                "rows": rows,
                "one_row_is": row,
                "source": source,
                "period": tables.CURRENT,
                "columns": _column_help(columns),
            }
        )
    for document in tables.DOCUMENTS:
        entries.append(
            {
                "file": document.name,
                "pages": document.pages,
                "content": document.what,
                "source": f"reports/results/{document.source}",
                "keys": list(document.keys),
            }
        )
    for name, what in zip(
        tables.MODEL_FILES,
        (
            "Mô hình lương bản biểu mẫu (pickle; nạp bằng predict.load_model)",
            "Định dạng và phiên bản scikit-learn của mô hình",
        ),
        strict=True,
    ):
        entries.append({"file": name, "pages": "5", "content": what, "source": "vnjobs train"})
    return entries


def manifest_of(folder: Path) -> dict:
    postings = pq.read_table(folder / tables.POSTINGS_FILE, columns=["role"])
    premium = _json(folder, "skills_premium_summary.json")
    model = _json(folder, "model_metrics.json")
    trend = checks.read_csv(folder / "market_entry_share.csv")
    trend = trend[(trend["period"] == "2022-2025") & (trend["measure"] == "full")]
    return {
        "usd_to_vnd": config.USD_TO_VND,
        "scikit_learn": _json(folder, settings.MODEL_META_FILE)["scikit_learn"],
        "money_unit": "triệu VND/tháng, danh nghĩa, trừ cột ghi lương thực",
        "periods": {"trend": tables.TREND, "current": tables.CURRENT},
        "samples": {
            "trend_postings": int(trend["n"].iloc[0]),
            "current_data_ai_postings": postings.num_rows,
            "current_data_ai_with_comparable_salary": premium["postings_comparable_salary"],
            "salary_premium_postings": premium["postings_in_sample"],
            "salary_model_postings": model["data"]["tech_rows"],
        },
        "salary_model_shown_on_web": model["web_gate"]["passed"],
        "files": _entries(folder),
    }


_README_INTRO = """# Dữ liệu công bố

Thư mục này do `uv run vnjobs export` tạo ra; đừng sửa tay. Đây là toàn bộ dữ liệu trang web đọc.
Không có nội dung tin, tiêu đề, tên công ty, địa chỉ hay thông tin liên hệ.

- Tiền là triệu VND/tháng, danh nghĩa, trừ cột ghi lương thực. USD đổi theo một tỷ giá: {rate}.
- Xu hướng chỉ tính {trend}. Hiện trạng Data/AI là {current}.
- Nhóm nguồn A, B, C là suy đoán từ cách viết lương.
- Số trong các bảng lấy nguyên từ `reports/results/`, không tính lại.
- Điều kiện sử dụng: xem [LICENSE.md](LICENSE.md). Mô tả dạng máy đọc được: `manifest.json`.
- Tệp `.joblib` là pickle của Python: chỉ nạp tệp do chính dự án này tạo.
"""


def readme(manifest: dict) -> str:
    rate = f"{manifest['usd_to_vnd']:,}".replace(",", ".") + " đồng/USD"
    lines = [_README_INTRO.format(rate=rate, trend=tables.TREND, current=tables.CURRENT)]
    lines += ["## Các tệp", "", "| Tệp | Trang web | Số dòng |", "|---|---|---:|"]
    for entry in manifest["files"]:
        lines.append(f"| `{entry['file']}` | {entry['pages']} | {entry.get('rows', '')} |")
    lines += [
        "",
        "Trang: 1 Toàn cảnh, 2 Nghề Data/AI, 3 Kỹ năng, 4 Lộ trình của tôi, 5 Ước lượng lương, "
        "6 Có tin được không.",
    ]
    for entry in manifest["files"]:
        lines += ["", f"## {entry['file']}", ""]
        if "one_row_is" in entry:
            lines.append(f"Mỗi dòng là {entry['one_row_is']}. Thời kỳ: {entry['period']}.")
        else:
            lines.append(f"{entry['content']}.")
        lines.append(f"Nguồn: `{entry['source']}`.")
        if "columns" in entry:
            lines += ["", "| Cột | Ý nghĩa |", "|---|---|"]
            lines += [f"| `{name}` | {text} |" for name, text in entry["columns"].items()]
        if "keys" in entry:
            lines.append("Khóa: " + ", ".join(f"`{key}`" for key in entry["keys"]) + ".")
    return "\n".join(lines) + "\n"


LICENSE_TEXT = """# Điều kiện sử dụng dữ liệu

Giấy phép này áp dụng cho dữ liệu trong thư mục này. Mã nguồn của dự án theo giấy phép MIT, tách
riêng (tệp `LICENSE` ở gốc kho mã).

## Nguồn và điều kiện

- Số liệu được tổng hợp từ bộ dữ liệu
  [tinixai/vietnamese-job-descriptions](https://huggingface.co/datasets/tinixai/vietnamese-job-descriptions),
  giấy phép [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Vì vậy bản tổng hợp
  này **chỉ được dùng cho mục đích phi thương mại** và phải **ghi nguồn**.
- Chỉ số giá tính từ tỷ lệ lạm phát của World Bank (chỉ tiêu FP.CPI.TOTL.ZG), dùng theo điều khoản
  của World Bank.
- Không có dữ liệu VietJobs, cũng không có mô hình học từ VietJobs.

## Khi dùng lại

Ghi rõ nguồn: bộ dữ liệu tinixai/vietnamese-job-descriptions (CC BY-NC 4.0), đã được tổng hợp và
xử lý bởi dự án này. Số liệu mô tả tin tuyển dụng, không phải toàn bộ thị trường việc làm, và
không kèm bảo đảm nào.
"""
