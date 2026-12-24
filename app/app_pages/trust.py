"""Page 6: how far the numbers on this site can be trusted."""

import pandas as pd
import streamlit as st
from ui import charts, data, fmt, layout

SOURCES = (("A", charts.BLUE), ("B", charts.ORANGE), ("C", charts.GREEN))
TASKS = {"skills": "Kỹ năng", "roles": "Vị trí Data/AI", "salary": "Lương", "provinces": "Tỉnh"}
METRICS = {"precision": "Precision", "recall": "Recall", "accuracy": "Đúng hoàn toàn"}
RESULTS = {
    "salary_nominal": "Lương ghi trong tin",
    "salary_real": "Lương trừ giá cả",
    "entry_field": "Người mới (chỉ ô kinh nghiệm)",
    "entry_text": "Người mới (đọc cả nội dung)",
    "disclosure": "Tin đọc được lương",
}


def interval(low: float, high: float, digits: int = 1) -> str:
    return fmt.span(fmt.number(low, digits), fmt.number(high, digits))


def false_trend() -> None:
    rates = data.table("trust_rates")
    rates = rates[rates["year"] <= 2025]
    pooled = rates[rates["source_group"] == "all"].sort_values("year")
    one = rates[rates["source_group"] == "A"].sort_values("year")
    changes = data.table("trust_changes")
    all_change = data.row(changes, source_group="all", end_year=2025)
    a_change = data.row(changes, source_group="A", end_year=2025)
    values = [pooled["per_10k"].tolist(), one["per_10k"].tolist()]
    chart = charts.lines(
        [str(y) for y in pooled["year"]],
        [("Gộp mọi nguồn", values[0], charts.ORANGE), ("Chỉ nguồn A", values[1], charts.BLUE)],
        [[fmt.number(v) for v in series] for series in values],
    )
    shown = pd.DataFrame(
        {
            "Năm": pooled["year"].astype(str).tolist(),
            "Gộp: trên 10.000 tin": [fmt.number(v) for v in values[0]],
            "Chỉ A: trên 10.000 tin": [fmt.number(v) for v in values[1]],
            "Tin Data/AI (gộp / A)": [
                f"{fmt.count(a)} / {fmt.count(b)}"
                for a, b in zip(pooled["data_ai"], one["data_ai"], strict=True)
            ],
        }
    )
    layout.figure(
        f"Gộp mọi nguồn, tin Data/AI tăng {fmt.number(all_change['ratio'])} lần; trong cùng một "
        f"nguồn chỉ {fmt.number(a_change['ratio'])} lần",
        f"Số tin Data/AI trên 10.000 tin tuyển dụng, 2022–2025. n = "
        f"{fmt.count(all_change['end_n'])} tin (gộp) và {fmt.count(a_change['end_n'])} tin (A) "
        "năm 2025.",
        chart,
        shown,
    )
    st.markdown(
        f"Trong nguồn A, mức tăng là {fmt.number(a_change['change_per_10k'])} tin trên 10.000, "
        f"khoảng tin cậy {interval(a_change['ci_low'], a_change['ci_high'])}. Khoảng này không "
        "chứa 0, nhưng **đầu dưới sát 0**: có tăng, chưa chắc tăng nhiều."
    )


def source_mix() -> None:
    mix = data.table("trust_source_mix")
    mix = mix[mix["basis"] == "deduplicated"]
    wide = mix.pivot(index="year", columns="source_group", values="share").sort_index()
    totals = mix.drop_duplicates("year").set_index("year")["n_year"].sort_index()
    years = [str(y) for y in wide.index]
    chart = charts.stacked_shares(
        years, [(f"Nguồn {g}", wide[g].tolist(), color) for g, color in SOURCES]
    )
    shown = pd.DataFrame(
        {"Năm": years, "Số tin": [fmt.count(v) for v in totals]}
        | {f"Nguồn {g}": [fmt.pct(v) for v in wide[g]] for g, _ in SOURCES}
    )
    layout.figure(
        "Năm 2026, nguồn dữ liệu đổi hẳn nên không so được với các năm trước",
        f"Phần tin của mỗi nguồn theo năm. n = {fmt.count(totals.sum())} tin sau khi bỏ tin đăng "
        "lại. Bộ dữ liệu không ghi tin lấy từ trang nào: **A, B, C là suy đoán** từ cách viết "
        "mức lương.",
        chart,
        shown,
    )
    rates = data.table("trust_rates")
    pooled = data.row(rates, year=2026, source_group="all")
    a_2026 = data.row(rates, year=2026, source_group="A")
    st.markdown(
        f"Vì thế con số gộp năm 2026 ({fmt.number(pooled['per_10k'])} tin Data/AI trên 10.000) "
        f"không phải là thị trường bùng nổ. Riêng nguồn A năm 2026 chỉ còn "
        f"{fmt.count(a_2026['data_ai'])} tin Data/AI, quá ít để kết luận."
    )


def fragile() -> None:
    gap = data.table("trust_entry_gap").set_index("scenario")
    st.subheader(
        "Data/AI mở cho người mới hơn thị trường? Đổi nguồn là đổi câu trả lời", anchor=False
    )
    names = {"all": "Mọi nguồn", "drop_A": "Bỏ A", "drop_B": "Bỏ B", "drop_C": "Bỏ C"}
    gap = gap.loc[list(names)]
    st.table(
        pd.DataFrame(
            {
                "Cách tính": list(names.values()),
                "Data/AI": gap["data_ai_share"].map(fmt.pct).tolist(),
                "Mọi ngành": gap["all_share"].map(fmt.pct).tolist(),
                "Tin Data/AI": gap["n_data_ai"].map(fmt.count).tolist(),
            }
        ),
        hide_index=True,
        border="horizontal",
        alt="Tỷ lệ tin người mới của Data/AI và mọi ngành khi bỏ từng nguồn",
    )
    trend = data.table("trust_trend_by_source")
    columns = {"Gộp mọi nguồn": "all", "Chỉ A": "only_A", "Bỏ A": "drop_A"}
    rows = {"Kết quả (2025 so với 2022)": list(RESULTS.values())}
    for title, scenario in columns.items():
        chosen = trend[trend["scenario"] == scenario].set_index("result")
        rows[title] = chosen.loc[list(RESULTS), "verdict"].tolist()
    layout.table_expander(
        "Kết quả toàn thị trường khi đổi nguồn",
        pd.DataFrame(rows),
        label="Xem thêm: bỏ nguồn thì xu hướng lương và người mới đổi ra sao",
    )


def method() -> None:
    st.header("Cách tính", anchor=False)
    st.markdown(
        "- **Bỏ tin đăng lại:** cùng năm, công ty, tiêu đề và mô tả thì chỉ đếm một lần.\n"
        "- **Xu hướng** chỉ tính 2022–2025 trong nguồn A. **Hiện trạng Data/AI** là 2025–2026, "
        "mọi nguồn.\n"
        "- **Lương một tin** là điểm giữa (trung bình nhân) của khoảng ghi trong tin, chỉ lấy tin "
        "ghi đủ hai đầu, theo tháng.\n"
        "- **Trung vị:** một nửa số tin thấp hơn, một nửa cao hơn. **Lương thực:** lương chia cho "
        "chỉ số giá, gốc 2022.\n"
        "- **Khoảng tin cậy 95%:** mức dao động hợp lý nếu tình cờ gặp một tập công ty hơi khác. "
        "Khoảng càng rộng, con số càng kém chắc.\n"
        f"- Nhóm dưới {data.MIN_N} tin thì không kết luận."
    )


def accuracy() -> None:
    report = data.document("accuracy")
    verdicts = report["verdicts"]
    missed = [v for v in verdicts if not v["passed"]]
    st.header("Máy đọc tin đúng đến đâu?", anchor=False)
    st.subheader(
        f"{len(verdicts) - len(missed)}/{len(verdicts)} chỉ số đạt ngưỡng đặt trước; "
        f"chưa đạt: {', '.join(TASKS[v['task']].lower() for v in missed) or 'không có'}",
        anchor=False,
    )
    st.caption(
        "Chấm một lần trên tập kiểm tra 100–150 mục mỗi việc. Precision: trong những gì máy đưa "
        "ra, bao nhiêu phần đúng. Recall: trong những gì cần tìm, máy tìm được bao nhiêu phần."
    )
    st.table(
        pd.DataFrame(
            {
                "Việc và chỉ số": [f"{TASKS[v['task']]}: {METRICS[v['metric']]}" for v in verdicts],
                "Đo được": [fmt.number(v["value"], 3) for v in verdicts],
                "Ngưỡng": [fmt.number(v["threshold"], 3) for v in verdicts],
                "Kết luận": ["Đạt" if v["passed"] else "Không đạt" for v in verdicts],
            }
        ),
        hide_index=True,
        border="horizontal",
        alt="Độ chính xác của bốn bộ đọc tin so với ngưỡng",
    )
    role_weakness(report)
    labelling(report["review"])


def role_weakness(report: dict) -> None:
    exact = report["tasks"]["roles"]["data_ai_exact"]
    errors = data.table("accuracy_errors")
    errors = errors[errors["task"] == "roles"]
    conflicting = data.row(errors, category="label_conflicts_with_guide")["errors"]
    st.markdown(
        f"**Điểm yếu cần biết:** tính theo trọng số (quy về mọi tiêu đề khác nhau), recall vị "
        f"trí Data/AI chỉ **{fmt.number(exact['weighted']['recall'], 3)}**, nên số tin Data/AI có "
        f"thể thấp hơn thật. {fmt.count(conflicting)}/{fmt.count(errors['errors'].sum())} lỗi vị "
        "trí nằm ở mục mà người duyệt đã đổi nhãn sơ bộ, và các nhãn đó có vẻ không khớp hướng "
        "dẫn gán nhãn. Nhận định này đưa ra sau khi đã thấy kết quả nên không trung lập; nhãn vẫn "
        "được giữ nguyên."
    )


def labelling(review: dict) -> None:
    roles, skills = review["roles"], review["skills"]
    st.markdown(
        "**Nhãn để chấm được tạo thế nào:** một mô hình ngôn ngữ đề xuất nhãn sơ bộ cho cả bốn "
        f"việc.\n- Vị trí ({fmt.count(roles['reviewed'])} tiêu đề): chủ dự án tự chọn trước khi "
        f"thấy nhãn sơ bộ; nhãn cuối khác nhãn sơ bộ ở {fmt.count(roles['changed'])} mục.\n"
        f"- Kỹ năng ({fmt.count(skills['reviewed'])} tin): chủ dự án xác nhận khi nhãn sơ bộ "
        f"hiện sẵn; {fmt.count(skills['changed'])} mục bị đổi. Vì vậy số về kỹ năng chủ yếu đo độ "
        "khớp với nhãn do mô hình đề xuất rồi được xác nhận.\n"
        "- Lương và tỉnh: không được người duyệt từng mục.\n\n"
        "Kỹ năng ngoài danh mục không được đo."
    )


def salary_model() -> None:
    metrics = data.document("model_metrics")
    gate = metrics["web_gate"]
    everything = metrics["test"]["all_tech"]
    form, data_ai = everything["form"], metrics["test"]["data_ai"]["form"]
    low, high = form["mae_improvement_ci95"]
    cover_low, cover_high = form["coverage_ci95"]
    ai_low, ai_high = data_ai["mae_improvement_ci95"]
    wanted_low, wanted_high = gate["required_coverage"]
    st.header("Mô hình ước lượng lương", anchor=False)
    verdict = "đạt cả hai điều kiện, nhưng sát ngưỡng" if gate["passed"] else "không đạt"
    st.subheader(f"Trên tin công nghệ, mô hình {verdict}", anchor=False)
    st.markdown(
        "Mô hình đoán một **khoảng** lương từ vị trí, kinh nghiệm, tỉnh và kỹ năng. Điều kiện "
        "đặt trước khi xem kết quả:\n"
        f"- Sai số trung bình thấp hơn cách đoán đơn giản ít nhất "
        f"{fmt.pct(gate['required_improvement'], 0)}: đo được **{fmt.pct(gate['improvement'])}** "
        f"(khoảng tin cậy {fmt.span(fmt.pct(low), fmt.pct(high))}).\n"
        f"- Khoảng “80%” phải chứa đúng lương thật trong {fmt.pct(wanted_low, 0)} đến "
        f"{fmt.pct(wanted_high, 0)} số tin: đo được **{fmt.pct(gate['coverage'])}** "
        f"({fmt.span(fmt.pct(cover_low), fmt.pct(cover_high))}).\n\n"
        f"n = {fmt.count(everything['n'])} tin kiểm tra.\n\n"
        "**Giới hạn:**\n"
        f"- Khoảng đoán rất rộng: một nửa số khoảng rộng từ {fmt.number(form['median_width'])} "
        "triệu/tháng trở lên.\n"
        f"- Riêng tin Data/AI (n = {fmt.count(metrics['test']['data_ai']['n'])}), chưa đủ bằng "
        f"chứng là hơn cách đoán đơn giản (mức giảm sai số "
        f"{fmt.span(fmt.pct(ai_low), fmt.pct(ai_high))}).\n"
        "- Chỉ học từ tin có ghi lương; với tin của nguồn C, mô hình thường đoán thấp.\n"
        "- Không dùng để định giá một người, một đề nghị cụ thể hay quyết định tuyển dụng."
    )


def limits() -> None:
    st.header("Những điều trang này không nói được", anchor=False)
    st.markdown(
        "- Tin tuyển dụng không phải toàn bộ việc làm, và không cho biết khả năng được nhận.\n"
        "- Lương là mức ghi trong tin, không phải lương thực nhận.\n"
        "- Hai thứ đi kèm nhau không có nghĩa thứ này gây ra thứ kia.\n"
        "- Nguồn của tin là suy đoán; đoán sai thì cách tách xu hướng đổi theo."
    )


def headline_figures() -> list[tuple[str, str]]:
    changes = data.table("trust_changes")
    groups = (("all", "tăng, nếu gộp nguồn"), ("A", "tăng, chỉ nguồn A"))
    return [
        (
            f"{fmt.number(data.row(changes, source_group=group, end_year=2025)['ratio'])} lần",
            label,
        )
        for group, label in groups
    ]


layout.answer(
    "Có tin được các con số này không?",
    headline_figures(),
    "Tin được để mô tả tin tuyển dụng, không tin được nếu gộp mọi nguồn rồi gọi là xu hướng.",
    "Hai con số lớn: tin Data/AI tăng bao nhiêu lần từ 2022 đến 2025. "
    "Cách thu thập dữ liệu đổi theo năm, lương chỉ đến từ tin có ghi lương, và máy đọc tin có "
    "sai sót đã đo. Trang này cho thấy từng điểm một.",
    "Phạm vi: toàn bộ dữ liệu 2022–2026.",
)
st.header("Một xu hướng giả", anchor=False)
false_trend()
source_mix()
fragile()
method()
accuracy()
salary_model()
limits()
