"""The frame every page shares: the answer first, then evidence with its table."""

from collections.abc import Sequence

import pandas as pd
import streamlit as st

from ui import charts, data, fmt
from vnjobs import config

SITE_NAME = "Soi Tin Tuyển Dụng"
SOURCE_URL = "https://huggingface.co/datasets/tinixai/vietnamese-job-descriptions"
LICENCE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"


def masthead() -> None:
    """Name of the site and what it reads, so a shared link explains itself."""
    try:
        counts = data.table("market_entry_by_source")
        total = data.row(counts, source_group="all, every year")["n"]
        read = f"Đọc {fmt.count(total)} tin tuyển dụng"
    except (data.DataUnavailable, KeyError):
        read = "Đọc tin tuyển dụng"  # the page itself reports the missing data
    with st.container(key="masthead", gap=None):
        st.markdown(f"**{SITE_NAME}**")
        st.caption(f"{read} để giúp người mới tìm việc Data/AI")


def answer(
    question: str,
    figures: Sequence[tuple[str, str]],
    headline: str,
    detail: str,
    scope: str,
) -> None:
    """The page's question, its short answer and what the answer covers."""
    st.title(question, anchor=False)
    short_answer(figures, headline, detail, scope)


def short_answer(
    figures: Sequence[tuple[str, str]], headline: str, detail: str, scope: str
) -> None:
    """``figures`` are (number, what it counts) pairs, written large."""
    with st.container(key="answer"):
        st.caption("TRẢ LỜI NGẮN")
        with st.container(horizontal=True, gap="large"):
            for index, (value, label) in enumerate(figures):
                with st.container(width="content", gap=None):
                    with st.container(key=f"answer-value-{index}"):
                        st.markdown(value)
                    st.caption(label)
        st.subheader(headline, anchor=False)
        st.markdown(detail)
    st.caption(scope)


def path_answer(steps: Sequence[tuple[str, str]], headline: str, detail: str, scope: str) -> None:
    """A short answer that is a sequence: ``steps`` are (name, what it gives) in order."""
    with st.container(key="answer"):
        st.caption("TRẢ LỜI NGẮN")
        with st.container(gap="xsmall"):
            for index, (name, note) in enumerate(steps):
                row = st.container(
                    horizontal=True, vertical_alignment="bottom", key=f"answer-step-{index}"
                )
                with row:
                    st.markdown(f"**{index + 1}\\. {name}**", width="content")
                    st.caption(note, width="content")
        st.subheader(headline, anchor=False)
        st.markdown(detail)
    st.caption(scope)


def figure(title: str, note: str, chart, rows: pd.DataFrame) -> None:
    """A chart titled with its conclusion, plus the same numbers as a table.

    The table is the route for keyboard and screen-reader users: chart tooltips
    need a pointer.
    """
    st.subheader(title, anchor=False)
    st.caption(note)
    st.plotly_chart(chart, config=charts.CONFIG, theme=None, alt=title)
    table_expander(title, rows)


def table_expander(title: str, rows: pd.DataFrame, label: str = "Xem bảng số") -> None:
    with st.expander(label):
        st.table(rows, hide_index=True, border="horizontal", alt=title)


def footer() -> None:
    st.divider()
    st.caption(
        f"Nguồn: bộ dữ liệu [tinixai/vietnamese-job-descriptions]({SOURCE_URL}), "
        f"giấy phép [CC BY-NC 4.0]({LICENCE_URL}); số liệu đã được tổng hợp và xử lý lại, "
        "chỉ dùng cho mục đích phi thương mại. Chỉ số giá từ World Bank. "
        "Đây là tin tuyển dụng, **không phải toàn bộ việc làm**, và không cho biết "
        "khả năng được nhận."
    )


def unavailable() -> None:
    st.error(
        "Chưa đọc được dữ liệu của trang này. Có thể dữ liệu đang được cập nhật: "
        "hãy tải lại trang sau ít phút.",
        title="Không có dữ liệu",
    )
    st.caption(
        f"Nếu bạn đang chạy trên máy mình: kiểm tra thư mục "
        f"`{config.PUBLISHED_DIR.name}` trong `data/`, hoặc tạo lại bằng "
        "`uv run vnjobs export`."
    )
