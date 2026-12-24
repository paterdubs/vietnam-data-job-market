"""Page 3: what postings of one role ask for."""

import pandas as pd
import streamlit as st
from ui import charts, data, fmt, layout, state

TOP = 10
READING = {
    "tăng": "nhiều hơn mọi tin",
    "giảm": "ít hơn mọi tin",
}


def specific_skills(role: str) -> pd.DataFrame:
    frame = data.table("skills_by_role")
    rows = frame[(frame["group"] == role) & ~frame["is_generic"]]
    return rows.sort_values("rank")


def top_skills(role: str, rows: pd.DataFrame) -> None:
    rows = rows.head(TOP)
    shares = rows["share"].tolist()
    chart = charts.ranked_bars(
        rows["skill"].tolist(),
        shares,
        [fmt.pct(v) for v in shares],
        intervals=list(zip(rows["company_low"], rows["company_high"], strict=True)),
    )
    shown = pd.DataFrame(
        {
            "Kỹ năng": rows["skill"],
            "Số tin nhắc": rows["count"].map(fmt.count),
            "Tỷ lệ": rows["share"].map(fmt.pct),
            "Khoảng tin cậy 95%": [
                fmt.span(fmt.pct(a), fmt.pct(b))
                for a, b in zip(rows["company_low"], rows["company_high"], strict=True)
            ],
        }
    )
    layout.figure(
        f"{rows['skill'].iloc[0]} được nhắc nhiều nhất trong tin {role}",
        f"Tỷ lệ tin có nhắc kỹ năng, n = {fmt.count(rows['n'].iloc[0])} tin {role} có phần yêu "
        "cầu. Vạch đen là khoảng tin cậy 95% (mức dao động hợp lý khi gặp tập công ty hơi khác).",
        chart,
        shown,
    )
    generic_note(role)


def generic_note(role: str) -> None:
    frame = data.table("skills_by_role")
    rows = frame[(frame["group"] == role) & frame["is_generic"]]
    if rows.empty:
        return
    listed = " và ".join(
        f"“{s}” ({fmt.pct(v)})" for s, v in zip(rows["skill"], rows["share"], strict=True)
    )
    st.caption(f"Để riêng vì quá chung, không phải thứ học được trong một khóa: {listed}.")


def entry_skills(role: str) -> None:
    st.header("Tin cho người mới có khác không?", anchor=False)
    frame = data.table("skills_entry")
    rows = frame[(frame["group"] == role) & ~frame["is_generic"]]
    rows = rows[rows["n_entry"] >= data.MIN_N].sort_values("rank_entry").head(8)
    if rows.empty:
        st.warning(
            f"{role} chưa đủ {data.MIN_N} tin cho người mới có phần yêu cầu, nên không so được. "
            "Hãy xem danh sách chung ở trên.",
            title="Cỡ mẫu nhỏ",
        )
        return
    chart = charts.pairs(
        rows["skill"].tolist(),
        rows["share_entry"].tolist(),
        rows["share_all"].tolist(),
        [
            f"{fmt.pct(a, 0)} · {fmt.pct(b, 0)}"
            for a, b in zip(rows["share_entry"], rows["share_all"], strict=True)
        ],
    )
    reading = rows["verdict"].map(lambda v: READING.get(v, "chưa đủ bằng chứng là khác"))
    shown = pd.DataFrame(
        {
            "Kỹ năng": rows["skill"],
            "Tin người mới": rows["share_entry"].map(fmt.pct),
            "Mọi tin": rows["share_all"].map(fmt.pct),
            "Chênh": rows["difference"].map(fmt.points),
            "Tin người mới nhắc": reading,
        }
    )
    layout.figure(
        f"Tin cho người mới ở {role} nhắc nhiều nhất: {', '.join(rows['skill'].head(3))}",
        f"Chấm xanh: tin cho người mới (n = {fmt.count(rows['n_entry'].iloc[0])}). "
        f"Chấm xám: mọi tin (n = {fmt.count(rows['n_all'].iloc[0])}). Số ghi theo thứ tự "
        "người mới · mọi tin. Ít được nhắc không có nghĩa là không cần học.",
        chart,
        shown,
    )
    different = shown[rows["verdict"].isin(list(READING))]
    if different.empty:
        st.markdown("Trong các kỹ năng trên, chưa đủ bằng chứng là kỹ năng nào khác giữa hai nhóm.")
    else:
        listed = "; ".join(
            f"{r['Kỹ năng']} {r['Tin người mới nhắc']}" for _, r in different.iterrows()
        )
        st.markdown(f"Khác rõ: {listed}.")


def together(role: str) -> None:
    st.header("Kỹ năng nào hay đi cùng nhau?", anchor=False)
    frame = data.table("skills_pairs_by_role")
    rows = frame[(frame["role"] == role) & (frame["ci_low"] > 1)]
    rows = rows.sort_values(["shared", "lift"], ascending=False).head(6)
    if rows.empty:
        st.info("Chưa có cặp kỹ năng nào đủ 30 tin chung và đi cùng nhau rõ rệt.")
        return
    names = [f"{a} + {b}" for a, b in zip(rows["skill_a"], rows["skill_b"], strict=True)]
    st.subheader(f"Trong tin {role}, {names[0]} hay xuất hiện cùng nhau", anchor=False)
    st.markdown(
        "“Gấp mấy lần” so số tin nhắc cả hai với mức sẽ gặp nếu hai kỹ năng chẳng liên quan "
        f"(1,0 là ngẫu nhiên). n = {fmt.count(rows['n'].iloc[0])} tin. Đi cùng nhau không có "
        "nghĩa phải học cả hai: tin có thể ghi “A hoặc B”."
    )
    st.table(
        pd.DataFrame(
            {
                "Cặp kỹ năng": names,
                "Tin nhắc cả hai": rows["shared"].map(fmt.count),
                "Gấp mấy lần": rows["lift"].map(lambda v: fmt.number(v, 2)),
            }
        ),
        hide_index=True,
        border="horizontal",
        alt=f"Các cặp kỹ năng hay đi cùng nhau trong tin {role}",
    )


def pay() -> None:
    st.header("Học kỹ năng nào thì lương cao hơn?", anchor=False)
    summary = data.document("skills_premium_summary")
    frame = data.table("skills_premium")
    frame = frame[~frame["is_generic"]].sort_values("skill")
    considered = len(frame)
    steps = [
        summary["raw_interval_excludes_zero"],
        summary["controlled_interval_excludes_zero"],
        summary["significant_after_adjustment"],
    ]
    labels = [
        "Nhìn thô: trông như có liên hệ",
        "So công bằng (giữ các yếu tố khác như nhau)",
        "Trừ đi việc thử quá nhiều kỹ năng cùng lúc",
    ]
    shown = pd.DataFrame({"Bước": labels, "Số kỹ năng còn lại": [fmt.count(s) for s in steps]})
    st.markdown(
        "**Chưa đủ bằng chứng để nói kỹ năng nào đi kèm lương cao hơn.** Đừng chọn kỹ năng "
        "để học chỉ vì một con số lương trên mạng."
    )
    layout.figure(
        f"{fmt.count(steps[0])} kỹ năng trông như đi kèm lương khác: so công bằng còn "
        f"{fmt.count(steps[1])}, trừ việc thử nhiều kỹ năng cùng lúc còn {fmt.count(steps[2])}",
        f"Số kỹ năng còn đáng tin qua từng bước, trên {fmt.count(considered)} kỹ năng được xét "
        f"(“AI”, “NoSQL” để riêng). “So công bằng” là so các tin giống nhau về vị trí, kinh "
        f"nghiệm, nơi làm, năm, nguồn và số kỹ năng liệt kê. "
        f"n = {fmt.count(summary['postings_in_sample'])} tin Data/AI "
        "mọi vị trí có lương và phần yêu cầu. Đây không phải bằng chứng rằng kỹ năng chẳng liên "
        "quan đến lương: mẫu còn nhỏ.",
        charts.ranked_bars(
            labels, steps, [fmt.count(s) for s in steps], colors=[charts.GREY] * 2 + [charts.BLUE]
        ),
        shown,
    )
    every_skill(frame)


def every_skill(frame: pd.DataFrame) -> None:
    def signed_share(value: float) -> str:
        return fmt.signed(value * 100) + "%"

    layout.table_expander(
        "Chênh lương đi kèm từng kỹ năng",
        pd.DataFrame(
            {
                "Kỹ năng": frame["skill"],
                "Số tin có": frame["n_with"].map(fmt.count),
                "Nhìn thô": frame["raw_difference"].map(signed_share),
                "So công bằng": frame["difference"].map(signed_share),
                "Khoảng tin cậy 95%": [
                    fmt.span(signed_share(a), signed_share(b))
                    for a, b in zip(frame["ci_low"], frame["ci_high"], strict=True)
                ],
                "Kết luận": frame["reading"],
            }
        ),
        label="Xem từng kỹ năng (xếp theo tên, không xếp theo lương)",
    )


def body(role: str) -> None:
    skills = specific_skills(role)
    if skills.empty or skills["n"].iloc[0] < data.MIN_N:
        st.warning(f"Chưa đủ {data.MIN_N} tin {role} để nói về kỹ năng.", title="Cỡ mẫu nhỏ")
        return
    top = skills.head(3)
    found = ", ".join(
        f"{s} có trong {fmt.pct(v)} tin" for s, v in zip(top["skill"], top["share"], strict=True)
    )
    layout.short_answer(
        [(fmt.pct(top["share"].iloc[0], 0), f"tin {role} nhắc {top['skill'].iloc[0]}")],
        f"Tin {role} nhắc nhiều nhất: {', '.join(top['skill'])}.",
        f"{found}. “Được nhắc tới” không có nghĩa là bắt buộc.",
        f"Phạm vi: {fmt.count(skills['n'].iloc[0])} tin {role} 2025–2026 có phần yêu cầu, "
        "mọi nguồn.",
    )
    top_skills(role, skills)
    entry_skills(role)
    together(role)
    pay()


st.title("Nên học kỹ năng nào cho vị trí mình nhắm?", anchor=False)
body(state.role_picker("Vị trí"))
