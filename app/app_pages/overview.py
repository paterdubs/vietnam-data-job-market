"""Page 1: is the 2022-2025 job market any better for someone starting out?"""

import pandas as pd
import streamlit as st
from ui import charts, data, fmt, layout

YEARS = (2022, 2023, 2024, 2025)
MEASURES = {
    "median_geometric": "Trung vị",
    "median_arithmetic": "Trung vị, lấy (thấp + cao) / 2",
    "trimmed_mean_geometric": "Trung bình cắt (bỏ 10% mỗi đầu)",
}
BANDS = ("1 năm", "2 năm", "3-4 năm", "5 năm trở lên")
ONE_YEAR_SCOPES = {"all": "Mọi ngành", "data_ai": "Data/AI"}
ONE_YEAR_COUNTINGS = {"text": "Chỉ câu trong nội dung", "all_signals": "Thêm tiêu đề, loại việc"}


def salary_lines() -> None:
    yearly = data.table("market_salary_year")
    rows = yearly[yearly["measure"] == "median_geometric"].sort_values("year")
    change = data.row(data.table("market_salary_change"), measure="median_geometric")
    nominal, real = rows["nominal"].tolist(), rows["real"].tolist()
    chart = charts.lines(
        [str(y) for y in rows["year"]],
        [("Lương ghi trong tin", nominal, charts.BLUE), ("Trừ giá cả", real, charts.ORANGE)],
        [[fmt.number(v) for v in nominal], [fmt.number(v) for v in real]],
    )
    shown = pd.DataFrame(
        {
            "Năm": rows["year"].astype(str),
            "Số tin có lương": rows["n"].map(fmt.count),
            "Lương ghi trong tin": rows["nominal"].map(fmt.number),
            "Trừ giá cả (giá 2022)": rows["real"].map(fmt.number),
        }
    )
    layout.figure(
        f"Lương ghi trong tin tăng {fmt.pct(change['nominal_change_pct'] / 100)}, "
        "nhưng trừ giá cả thì gần như đứng yên",
        f"Triệu đồng/tháng, trung vị (một nửa số tin thấp hơn mức này). "
        f"n = {fmt.count(change['n_2022'])} tin (2022) và "
        f"{fmt.count(change['n_2025'])} tin (2025).",
        chart,
        shown,
    )


def real_change() -> None:
    change = data.table("market_salary_change").set_index("measure").loc[list(MEASURES)]
    low, high = change["real_low"].tolist(), change["real_high"].tolist()
    values = change["real_change_pct"].tolist()
    chart = charts.ranges(
        list(MEASURES.values()),
        low,
        values,
        high,
        [fmt.change_pct(v) for v in values],
        zero_line=True,
        suffix="%",
    )
    shown = pd.DataFrame(
        {
            "Cách đo": list(MEASURES.values()),
            "Lương thực 2025 so với 2022": [fmt.change_pct(v) for v in values],
            "Khoảng tin cậy 95%": [
                fmt.span(fmt.change_pct(a), fmt.change_pct(b))
                for a, b in zip(low, high, strict=True)
            ],
        }
    )
    layout.figure(
        "Đo cách nào cũng chưa đủ bằng chứng là sức mua tăng hay giảm",
        "Chấm là con số đo được; vạch là khoảng tin cậy 95%, tức mức dao động hợp lý nếu "
        "gặp một tập công ty hơi khác. Vạch chạm số 0 nghĩa là chưa kết luận được. "
        f"n = {fmt.count(change['n_2025'].iloc[0])} tin năm 2025.",
        chart,
        shown,
    )


def experience() -> None:
    frame = data.table("market_salary_experience")
    rows = frame[frame["year"] == 2025].set_index("group").loc[list(BANDS)].reset_index()
    rows = rows[rows["n"] >= data.MIN_N]
    if rows.empty:
        st.info("Chưa đủ tin để so lương theo kinh nghiệm.")
        return
    chart = charts.ranges(
        [f"Đòi {band}" for band in rows["group"]],
        rows["p25"].tolist(),
        rows["median"].tolist(),
        rows["p75"].tolist(),
        [fmt.number(v) for v in rows["median"]],
    )
    shown = pd.DataFrame(
        {
            "Kinh nghiệm yêu cầu": rows["group"],
            "Số tin": rows["n"].map(fmt.count),
            "Trung vị": rows["median"].map(fmt.number),
            "Nửa giữa số tin": [
                fmt.span(fmt.number(a), fmt.number(b))
                for a, b in zip(rows["p25"], rows["p75"], strict=True)
            ],
        }
    )
    layout.figure(
        "Tin đòi nhiều năm kinh nghiệm hơn ghi lương cao hơn",
        f"Năm 2025, triệu đồng/tháng. Chấm là trung vị, vạch là nửa giữa số tin. "
        f"n = {fmt.count(rows['n'].sum())} tin. Đây là khác biệt giữa các tin, không phải "
        "mức lương sẽ tăng thêm sau mỗi năm đi làm.",
        chart,
        shown,
    )


def entry_share() -> None:
    frame = data.table("market_entry_share")
    rows = frame[(frame["measure"] == "full") & frame["period"].isin([str(y) for y in YEARS])]
    values = rows["share"].tolist()
    chart = charts.lines(
        rows["period"].astype(str).tolist(),
        [("Tin nhận người mới", values, charts.BLUE)],
        [[fmt.pct(v) for v in values]],
        height=210,
        tick_format=".0%",
        intervals=list(zip(rows["ci_low"], rows["ci_high"], strict=True)),
    )
    shown = pd.DataFrame(
        {
            "Năm": rows["period"].astype(str),
            "Số tin": rows["n"].map(fmt.count),
            "Tỷ lệ nhận người mới": rows["share"].map(fmt.pct),
            "Khoảng tin cậy 95%": [
                fmt.span(fmt.pct(a), fmt.pct(b))
                for a, b in zip(rows["ci_low"], rows["ci_high"], strict=True)
            ],
        }
    )
    latest = data.row(rows, period="2025")
    layout.figure(
        f"Năm 2025, {fmt.pct(latest['share'])} tin nhận người mới; chưa đủ bằng chứng là tăng",
        f"Mọi ngành. Người mới: thực tập, fresher, dưới 1 năm, không yêu cầu kinh nghiệm, hoặc "
        f"ghi “1 năm” nhưng nội dung nhận người chưa có kinh nghiệm. Vạch dọc là khoảng tin cậy "
        f"95%. n = {fmt.count(latest['n'])} tin năm 2025.",
        chart,
        shown,
    )


def one_year_cell(frame: pd.DataFrame, scope: str, source: str, counting: str) -> str:
    """A share with its numerator and denominator, or why there is none."""
    found = frame[
        (frame["scope"] == scope)
        & (frame["source_group"] == source)
        & (frame["counting"] == counting)
        & (frame["n"] >= data.MIN_N)
    ]
    if found.empty:
        return f"Chưa đủ {data.MIN_N} tin"
    cell = found.iloc[0]
    text = f"**{fmt.pct(cell['share'])}** ({fmt.count(cell['count'])}/{fmt.count(cell['n'])})"
    if scope == "data_ai":
        low, high = fmt.pct(cell["company_low"]), fmt.pct(cell["company_high"])
        text += f", khoảng {fmt.span(low, high)}"
    return text


def one_year_table(frame: pd.DataFrame, source: str, description: str) -> None:
    columns = {"Đếm theo": list(ONE_YEAR_COUNTINGS.values())}
    for scope, title in ONE_YEAR_SCOPES.items():
        columns[title] = [
            one_year_cell(frame, scope, source, counting) for counting in ONE_YEAR_COUNTINGS
        ]
    st.table(pd.DataFrame(columns), hide_index=True, border="horizontal", alt=description)


def one_year() -> None:
    frame = data.table("market_entry_one_year")
    st.subheader(
        "Tin “1 năm” chưa chắc đòi kinh nghiệm: đọc cả tiêu đề lẫn phần yêu cầu", anchor=False
    )
    st.markdown(
        "**Nguồn nhóm A, 2022–2025.** Phần tin ghi đúng “1 năm” mà vẫn nhận người chưa có kinh "
        "nghiệm, đếm theo hai cách:"
    )
    one_year_table(frame, "A", "Tin “1 năm” nhận người mới, nguồn nhóm A, 2022–2025")
    st.markdown(
        "Đổi cách đếm thì thứ tự giữa Data/AI và mọi ngành cũng đổi, nên bảng này không cho "
        "biết bên nào dễ vào hơn. **Khi tìm việc, đừng kết luận chỉ từ dòng “1 năm”:** xem tiêu "
        "đề có ghi thực tập, fresher không, và luôn đọc phần yêu cầu vì tiêu đề chỉ giúp một phần."
    )
    st.markdown(
        "**Nguồn nhóm C, 2025–2026** (nơi có phần lớn tin Data/AI hai năm này): tỷ lệ thấp hơn "
        "nhiều ở cả hai nhóm."
    )
    one_year_table(frame, "C", "Tin “1 năm” nhận người mới, nguồn nhóm C, 2025–2026")
    st.caption(
        "“Khoảng” là khoảng tin cậy 95%, lấy mẫu lại theo công ty. Gợi ý cho người mới nằm "
        "trong tệp `reports/fresher_data_2026.md` của dự án."
    )


def entry_salary() -> None:
    latest = data.row(data.table("market_entry_salary"), year=2025)
    st.markdown(
        f"**Lương đi kèm:** năm 2025, trung vị ở tin cho người mới là "
        f"{fmt.number(latest['median_entry'])} triệu/tháng "
        f"(n = {fmt.count(latest['n_entry'])}), ở các tin khác là "
        f"{fmt.number(latest['median_other'])} triệu (n = {fmt.count(latest['n_other'])})."
    )


changes = data.table("market_salary_change")
typical = data.row(changes, measure="median_geometric")
layout.answer(
    "Đi làm bây giờ có khá hơn năm 2022 không?",
    [
        (
            f"{fmt.change_pct(changes['real_change_pct'].min())} đến "
            f"{fmt.change_pct(changes['real_change_pct'].max())}",
            "sức mua của lương ghi trong tin, 2025 so với 2022",
        )
    ],
    "Chưa thấy khá hơn rõ rệt.",
    f"Lương ghi trong tin tăng {fmt.pct(typical['nominal_change_pct'] / 100)}, nhưng giá cả cũng "
    "tăng: con số lớn ở trên là phần còn lại sau khi trừ giá, tùy cách đo. Tỷ lệ tin nhận người "
    "mới cũng chưa đủ bằng chứng là tăng.",
    "Phạm vi: tin tuyển dụng mọi ngành, 2022–2025, của một nguồn thu thập đều qua các năm "
    "(nhóm A). Không riêng Data/AI.",
)
st.header("Lương và giá cả", anchor=False)
salary_lines()
real_change()
experience()
st.header("Cơ hội cho người mới", anchor=False)
entry_share()
one_year()
entry_salary()
