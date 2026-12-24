"""Page 2: which Data/AI role to aim for."""

import pandas as pd
import streamlit as st
from ui import charts, data, fmt, layout, state


def colors(roles: list[str], chosen: str) -> list[str]:
    """The reader's role in blue, the others in grey."""
    return [charts.BLUE if r == chosen else charts.GREY for r in roles]


def percent_span(low: float, high: float) -> str:
    return fmt.span(fmt.pct(low), fmt.pct(high))


def postings(chosen: str) -> None:
    structure = data.table("roles_structure")
    rows = structure[
        (structure["group"] == data.ALL_ROLES) & (structure["dimension"] == "role")
    ].set_index("item")
    rows = rows.loc[list(state.ROLES)]
    shares = rows["share"].tolist()
    chart = charts.ranked_bars(
        list(state.ROLES),
        shares,
        [fmt.pct(v) for v in shares],
        colors=colors(list(state.ROLES), chosen),
        intervals=list(zip(rows["company_low"], rows["company_high"], strict=True)),
    )
    shown = pd.DataFrame(
        {
            "Vị trí": list(state.ROLES),
            "Số tin": rows["count"].map(fmt.count).tolist(),
            "Phần trong tin Data/AI": [fmt.pct(v) for v in shares],
            "Khoảng tin cậy 95%": [
                percent_span(a, b)
                for a, b in zip(rows["company_low"], rows["company_high"], strict=True)
            ],
        }
    )
    layout.figure(
        "Data Analyst và AI/ML Engineer nhiều tin nhất, gần như ngang nhau",
        f"Phần của mỗi vị trí trong {fmt.count(rows['n'].iloc[0])} tin Data/AI. Vạch đen là "
        "khoảng tin cậy 95% (mức dao động hợp lý nếu gặp một tập công ty hơi khác). "
        "BI và Database Administrator mỗi vị trí chưa đủ 30 tin nên không xếp hạng.",
        chart,
        shown,
    )
    orders = data.table("trust_orderings")
    orders = orders[(orders["result"] == "role_order") & (orders["scenario"] == "drop_A")]
    first = data.row(orders, item="AI/ML Engineer")
    second = data.row(orders, item="Data Analyst")
    st.markdown(
        f"**Thứ hạng này không vững:** bỏ một nguồn dữ liệu (nhóm A) thì AI/ML Engineer "
        f"({fmt.pct(first['value'])}) đứng trên Data Analyst ({fmt.pct(second['value'])})."
    )


def disclosure_shares() -> pd.Series:
    frame = data.table("roles_salary_disclosure")
    return frame[frame["breakdown"] == "role"].set_index("role")["share"]


def salary(chosen: str) -> None:
    frame = data.table("roles_salary")
    rows = frame[(frame["breakdown"] == "role") & (frame["n"] >= data.MIN_N)]
    rows = rows.sort_values("median", ascending=False, kind="stable")
    disclosed = disclosure_shares()
    roles = rows["role"].tolist()
    chart = charts.ranges(
        [f"{r} · {fmt.pct(disclosed[r], 0)} tin có ghi lương" for r in roles],
        rows["p25"].tolist(),
        rows["median"].tolist(),
        rows["p75"].tolist(),
        [fmt.number(v) for v in rows["median"]],
        colors=colors(roles, chosen),
    )
    shown = pd.DataFrame(
        {
            "Vị trí": roles,
            "Số tin có lương": rows["n"].map(fmt.count).tolist(),
            "Tỷ lệ tin có lương": [fmt.pct(disclosed[r]) for r in roles],
            "Trung vị": rows["median"].map(fmt.number).tolist(),
            "Nửa giữa số tin": [
                fmt.span(fmt.number(a), fmt.number(b))
                for a, b in zip(rows["p25"], rows["p75"], strict=True)
            ],
        }
    )
    total = data.row(frame, breakdown="all")
    all_postings = data.table("roles_totals")["n"].iloc[0]
    layout.figure(
        "AI/ML Engineer và Data Engineer ghi lương cao hơn Data Analyst, nhưng chưa kiểm chắc "
        "được khi bỏ nguồn",
        f"Triệu đồng/tháng. Chấm là trung vị (một nửa số tin thấp hơn mức này), vạch là nửa "
        f"giữa số tin. Chỉ {fmt.count(total['n'])}/{fmt.count(all_postings)} tin ghi lương so "
        "được, nên đây không phải lương của mọi công việc. Data Scientist chưa đủ 30 tin có "
        "lương nên không hiện.",
        chart,
        shown,
    )
    salary_caveats()


def salary_caveats() -> None:
    contrast = data.table("roles_salary_contrast")
    gap = data.row(contrast, item_a="AI/ML Engineer", item_b="Data Analyst")
    engineers = data.row(contrast, item_a="Data Engineer", item_b="Data Analyst")
    orders = data.table("trust_orderings")
    without_c = orders[(orders["result"] == "role_salary_order") & (orders["scenario"] == "drop_C")]
    ai = data.row(without_c, item="AI/ML Engineer")
    analyst = data.row(without_c, item="Data Analyst")
    unchecked = ""
    if "Data Engineer" not in set(without_c["item"]):
        unchecked = f" Bỏ nhóm C thì không đủ {data.MIN_N} tin để kiểm lại."
    st.markdown(
        f"- Data Engineer cao hơn Data Analyst {fmt.number(engineers['difference'])} triệu "
        f"(khoảng tin cậy "
        f"{fmt.span(fmt.number(engineers['ci_low']), fmt.number(engineers['ci_high']))})."
        f"{unchecked}\n"
        f"- AI/ML Engineer cao hơn Data Analyst {fmt.number(gap['difference'])} triệu, nhưng "
        f"**không vững**: bỏ nguồn nhóm C thì còn {fmt.number(ai['value'])} triệu "
        f"(n = {fmt.count(ai['n'])}) so với {fmt.number(analyst['value'])} triệu "
        f"(n = {fmt.count(analyst['n'])}).\n"
        "- Giữa AI/ML Engineer và Data Engineer chưa đủ bằng chứng là khác nhau."
    )


def entry(chosen: str) -> None:
    frame = data.table("roles_entry")
    rows = frame.set_index("group").loc[list(state.ROLES)]
    overall = data.row(frame, group=data.ALL_ROLES)
    shares = rows["share"].tolist()
    chart = charts.ranked_bars(
        list(state.ROLES),
        shares,
        [fmt.pct(v) for v in shares],
        colors=colors(list(state.ROLES), chosen),
        intervals=list(zip(rows["company_low"], rows["company_high"], strict=True)),
    )
    shown = pd.DataFrame(
        {
            "Vị trí": list(state.ROLES),
            "Số tin": rows["n"].map(fmt.count).tolist(),
            "Tỷ lệ nhận người mới": [fmt.pct(v) for v in shares],
            "Khoảng tin cậy 95%": [
                percent_span(a, b)
                for a, b in zip(rows["company_low"], rows["company_high"], strict=True)
            ],
        }
    )
    layout.figure(
        f"Khoảng {fmt.pct(overall['share'], 0)} tin Data/AI nhận người mới; chưa vị trí nào "
        "rõ ràng mở hơn",
        f"Vạch đen là khoảng tin cậy 95%; các vạch chồng nhau nghĩa là chưa phân được hơn kém. "
        f"n = {fmt.count(overall['n'])} tin, 2025–2026. Tỷ lệ của 2025 và 2026 đến từ các nguồn "
        "khác nhau, nên chênh giữa hai năm không phải xu hướng.",
        chart,
        shown,
    )


def role_facts(role: str) -> None:
    structure = data.table("roles_structure")
    count = data.row(structure, group=data.ALL_ROLES, dimension="role", item=role)
    entry_row = data.row(data.table("roles_entry"), group=role)
    share = data.row(data.table("roles_salary_disclosure"), breakdown="role", role=role)
    facts = [
        f"**{fmt.count(count['count'])} tin**, trong đó {fmt.pct(entry_row['share'])} nhận "
        "người mới.",
        f"{fmt.pct(share['share'])} tin ghi lương so được "
        f"({fmt.count(share['count'])}/{fmt.count(share['n'])}).",
        *one_year(role),
    ]
    salaries = data.table("roles_salary")
    cell = salaries[(salaries["breakdown"] == "role") & (salaries["role"] == role)]
    enough = not cell.empty and cell["n"].iloc[0] >= data.MIN_N
    if enough:
        found = cell.iloc[0]
        facts.append(
            f"Lương: trung vị **{fmt.number(found['median'])} triệu/tháng**, nửa giữa số tin từ "
            f"{fmt.number(found['p25'])} đến {fmt.number(found['p75'])} triệu "
            f"(n = {fmt.count(found['n'])})."
        )
    st.markdown("\n".join(f"- {fact}" for fact in facts))
    if not enough:
        st.warning(
            f"Chưa đủ {data.MIN_N} tin có lương cho {role} (có {fmt.count(share['count'])}), "
            "nên không đưa ra mức lương.",
            title="Cỡ mẫu nhỏ",
        )


def one_year(role: str) -> list[str]:
    """The one-year fact for a role, when its sample is large enough."""
    frame = data.optional_table("roles_entry_one_year")
    if frame is None or role not in set(frame["group"]):
        return []
    found = data.row(frame, group=role)
    if found["n"] < data.MIN_N:
        return []
    return [
        f"Trong tin ghi đúng “1 năm”, chỉ {fmt.pct(found['share'])} nhận người chưa có kinh nghiệm "
        f"(n = {fmt.count(found['n'])}; tin 2025–2026, tính cả tiêu đề và loại việc)."
    ]


def role_experience(role: str) -> None:
    frame = data.table("roles_salary")
    rows = frame[
        (frame["breakdown"] == "role_experience")
        & (frame["role"] == role)
        & (frame["n"] >= data.MIN_N)
    ]
    if rows.empty:
        st.info(f"Chưa có nhóm kinh nghiệm nào của {role} đủ {data.MIN_N} tin có lương.")
        return
    st.markdown("**Lương theo số năm kinh nghiệm yêu cầu** (chỉ nhóm đủ 30 tin)")
    st.table(
        pd.DataFrame(
            {
                "Kinh nghiệm": rows["experience_band"],
                "Trung vị (triệu)": rows["median"].map(fmt.number),
                "Số tin": rows["n"].map(fmt.count),
            }
        ),
        hide_index=True,
        border="horizontal",
        alt=f"Lương theo kinh nghiệm của {role}",
    )


def role_skills(role: str) -> None:
    frame = data.table("skills_by_role")
    rows = frame[(frame["group"] == role) & ~frame["is_generic"]].nsmallest(5, "rank")
    if rows.empty or rows["n"].iloc[0] < data.MIN_N:
        st.info("Chưa đủ tin để liệt kê kỹ năng.")
        return
    listed = ", ".join(
        f"{s} ({fmt.pct(v, 0)})" for s, v in zip(rows["skill"], rows["share"], strict=True)
    )
    st.markdown(f"**Kỹ năng được nhắc nhiều:** {listed}. n = {fmt.count(rows['n'].iloc[0])} tin.")
    st.page_link("app_pages/skills.py", label="Xem đủ kỹ năng", icon=":material/arrow_forward:")


def places() -> None:
    structure = data.table("roles_structure")
    where = structure[
        (structure["group"] == data.ALL_ROLES) & (structure["dimension"] == "province")
    ]
    hanoi = data.row(where, item="Hà Nội")
    hcm = data.row(where, item="TP. Hồ Chí Minh")
    st.header("Làm ở đâu", anchor=False)
    st.markdown(
        f"Trong {fmt.count(hanoi['n'])} tin Data/AI, Hà Nội chiếm {fmt.pct(hanoi['share'])}, "
        f"TP. Hồ Chí Minh {fmt.pct(hcm['share'])}. **Việc Hà Nội đứng trước không vững:** bỏ "
        "nguồn nhóm C thì TP. Hồ Chí Minh đứng trước."
    )


def headline_figures() -> list[tuple[str, str]]:
    structure = data.table("roles_structure")
    found = []
    for role in ("Data Analyst", "AI/ML Engineer"):
        cell = data.row(structure, group=data.ALL_ROLES, dimension="role", item=role)
        found.append((fmt.pct(cell["share"]), f"là {role}"))
    return found


layout.answer(
    "Nên nhắm vị trí Data/AI nào?",
    headline_figures(),
    "Data Analyst hoặc AI/ML Engineer có nhiều tin Data/AI nhất.",
    "AI/ML Engineer và Data Engineer ghi lương cao hơn Data Analyst, nhưng chưa chắc: khi bỏ một "
    "nguồn dữ liệu, khoảng cách của AI/ML Engineer thu hẹp nhiều, còn Data Engineer không đủ tin "
    "để kiểm lại. Số tin nhiều hay lương ghi cao không nói lên bạn dễ được nhận hơn.",
    "Phạm vi: tin Data/AI 2025–2026, mọi nguồn. Đây là hiện trạng, không phải xu hướng.",
)
chosen = state.role_picker("Bạn đang nhắm vị trí nào?")
st.header("Số tin", anchor=False)
postings(chosen)
st.header("Lương ghi trong tin", anchor=False)
salary(chosen)
st.header("Cơ hội cho người mới", anchor=False)
entry(chosen)
st.header(f"Xem kỹ: {chosen}", anchor=False)
role_facts(chosen)
role_skills(chosen)
role_experience(chosen)
places()
