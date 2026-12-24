"""Page 5: the pay range that postings like a profile usually state."""

import pandas as pd
import streamlit as st
from ui import charts, data, fmt, layout, state

from vnjobs import VnjobsError
from vnjobs.salary_model import predict

ROLES = (
    "Data Analyst",
    "AI/ML Engineer",
    "Data Engineer",
    "Data Scientist",
    "BI",
    "Database Administrator",
)
# URL value -> (years handed to the model, label). One entry per experience band of the data.
EXPERIENCE = {
    "0": (0, "Chưa có hoặc dưới 1 năm"),
    "1": (1, "1 năm"),
    "2": (2, "2 năm"),
    "3": (3, "3–4 năm"),
    "5": (5, "5 năm trở lên"),
}
ANY_PLACE = ""
# A range is shown from MIN_N similar postings on, with a warning below this many.
FEW_SIMILAR = 100
# The role whose coverage is known to fall short; it is named to every visitor.
WEAK_ROLE = "AI/ML Engineer"
ADVERTISED = (
    "Đây là **lương ghi trong tin tuyển dụng**, không phải lương bạn sẽ nhận, "
    "và không dùng để định giá một người."
)


def money(low: float, high: float) -> str:
    return f"{fmt.number(low)}–{fmt.number(high)}"


def pick_experience() -> str:
    return state.url_select(
        "Số năm kinh nghiệm", "kn", list(EXPERIENCE), "0", lambda key: EXPERIENCE[key][1]
    )


def actual_cell(role: str, years: int) -> pd.Series | None:
    """The published percentiles for this role and experience, if there are enough postings."""
    frame = data.table("roles_salary")
    rows = frame[
        (frame["breakdown"] == "role_experience")
        & (frame["role"] == role)
        & (frame["experience_band"] == predict.experience_band(years))
        & (frame["n"] >= data.MIN_N)
    ]
    return None if rows.empty else rows.iloc[0]


def model_answer(estimate: predict.Estimate, scope: str) -> None:
    similar = fmt.count(estimate.n_similar)
    if not estimate.is_reportable:
        layout.short_answer(
            [(similar, "tin tương tự trong dữ liệu")],
            "Quá ít tin tương tự nên không đưa con số.",
            f"Cần ít nhất {data.MIN_N} tin cùng vị trí, kinh nghiệm và nơi làm. Hãy thử bỏ chọn "
            "nơi làm, hoặc chọn mức kinh nghiệm khác.",
            scope,
        )
        return
    layout.short_answer(
        [(money(estimate.low, estimate.high), "triệu đồng/tháng, khoảng “80%”")],
        f"Số ở giữa: khoảng {fmt.number(estimate.middle)} triệu.",
        f"Ước lượng kèm {similar} tin tương tự. {ADVERTISED}",
        scope,
    )
    if estimate.n_similar < FEW_SIMILAR:
        st.warning(
            f"Chỉ có {similar} tin tương tự. Hãy coi con số là tham khảo.", title="Cỡ mẫu nhỏ"
        )


def comparison(role: str, years: int, estimate: predict.Estimate | None) -> None:
    st.header("Tin thực tế ghi bao nhiêu?", anchor=False)
    cell = actual_cell(role, years)
    band = predict.experience_band(years)
    if cell is None:
        st.warning(
            f"Chưa đủ {data.MIN_N} tin {role} ở mức “{band}” có lương để nói tin thực tế ghi "
            "bao nhiêu.",
            title="Cỡ mẫu nhỏ",
        )
        return
    rows = [("Tin thật: một nửa ở giữa", cell["p25"], cell["median"], cell["p75"], charts.GREY)]
    if estimate is not None and estimate.is_reportable:
        model = ("Ước lượng: khoảng “80%”", estimate.low, estimate.middle, estimate.high)
        rows.insert(0, (*model, charts.BLUE))
    labels, lows, middles, highs, colors = zip(*rows, strict=True)
    shown = pd.DataFrame(
        {
            "Cách nhìn": labels,
            "Từ": [fmt.number(v) for v in lows],
            "Số giữa": [fmt.number(v) for v in middles],
            "Đến": [fmt.number(v) for v in highs],
        }
    )
    layout.figure(
        f"Một nửa tin {role}, {band.lower()}, ghi từ {fmt.number(cell['p25'])} đến "
        f"{fmt.number(cell['p75'])} triệu (n = {fmt.count(cell['n'])})",
        "Triệu đồng/tháng, mọi nơi và mọi kỹ năng, tin 2025–2026. Chấm là trung vị (một nửa tin "
        "thấp hơn, một nửa cao hơn). Hai thanh đo khác nhau: ước lượng nhắm bao 8 trong 10 tin, "
        "thanh tin thật chỉ bao một nửa.",
        charts.ranges(
            labels, lows, middles, highs, [fmt.number(v) for v in middles], colors=colors
        ),
        shown,
    )


def role_coverage(errors: pd.DataFrame, role: str, floor: float) -> str:
    rows = errors[
        (errors["dimension"] == "role") & (errors["value"] == role) & (errors["model"] == "form")
    ]
    if rows.empty or not rows["conclusive"].iloc[0]:
        n = 0 if rows.empty else rows["n"].iloc[0]
        return f"Riêng {role} chỉ có {fmt.count(n)} tin kiểm tra: **chưa đo được** độ phủ."
    found = rows.iloc[0]
    only = "chỉ " if found["coverage"] < floor else ""
    return (
        f"Với {role}, khoảng này {only}phủ **{fmt.pct(found['coverage'])}** "
        f"trên {fmt.count(found['n'])} tin kiểm tra."
    )


def how_to_read(role: str) -> None:
    st.header("Đọc con số này thế nào", anchor=False)
    metrics = data.document("model_metrics")
    errors = data.table("model_errors")
    gate, test = metrics["web_gate"], metrics["test"]
    floor = gate["required_coverage"][0]
    weak = [role_coverage(errors, WEAK_ROLE, floor)]
    if role != WEAK_ROLE:
        weak.append(role_coverage(errors, role, floor))
    data_ai = test["data_ai"]
    proven = data_ai["form"]["mae_improvement_ci95"][0] > 0
    lines = [
        f"**Khoảng “80%”**: thử trên {fmt.count(test['all_tech']['n'])} tin chưa dùng để học "
        f"(“tập kiểm tra”, phần lớn là tin công nghệ khác), {fmt.pct(gate['coverage'])} số tin "
        f"có lương nằm trong khoảng, tức khoảng {round(gate['coverage'] * 10)} trong 10.",
        f"**Riêng Data/AI** ({fmt.count(data_ai['n'])} tin kiểm tra): "
        + (
            "mô hình sai ít hơn cách tra trung vị đơn giản."
            if proven
            else "**chưa đủ bằng chứng** là mô hình tốt hơn cách tra trung vị đơn giản."
        ),
        *weak,
    ]
    source = data.row(errors, dimension="source_group", value="C", model="form")
    if source["mean_error"] < 0:
        lines.append(
            f"Mô hình thường **đoán thấp** với tin của nhóm nguồn C (trung bình thấp hơn "
            f"{fmt.number(-source['mean_error'])} triệu, {fmt.count(source['n'])} tin kiểm tra). "
            "Phần lớn tin Data/AI hiện nay đến từ nhóm này."
        )
    st.markdown("\n".join(f"- {line}" for line in lines))


def model_page() -> None:
    model = data.salary_model()
    slot = st.container()
    role = state.role_picker("Vị trí", [r for r in ROLES if r in model.roles])
    key = pick_experience()
    years = EXPERIENCE[key][0]
    place = state.url_select(
        "Nơi làm việc",
        "tinh",
        [ANY_PLACE, *model.provinces],
        ANY_PLACE,
        lambda name: name or "Không chọn",
    )
    skills = state.url_multiselect(
        "Kỹ năng bạn có (không bắt buộc)",
        "co",
        list(model.skills),
        placeholder="Gõ tên để tìm",
    )
    if skills:
        st.caption(
            "Số đổi theo kỹ năng là **khác biệt giữa các tin** có và không nhắc kỹ năng đó, "
            "không phải tác dụng của việc học nó. Đừng hiểu là học thêm thì lương tăng."
        )
    try:
        estimate = model.predict(role, years, place or None, skills)
    except VnjobsError:
        with slot:
            st.warning("Chưa ước lượng được cho lựa chọn này. Hãy đổi một lựa chọn ở dưới.")
        return
    scope = f"{role} · {EXPERIENCE[key][1]} · {place or 'chưa chọn nơi làm'}"
    with slot:
        known = f"{len(skills)} kỹ năng" if skills else "chưa chọn kỹ năng"
        model_answer(estimate, f"Hồ sơ: {scope} · {known}.")
    if not place:
        st.caption("Chưa chọn nơi làm thì ước lượng kém tin cậy hơn.")
    comparison(role, years, estimate)
    how_to_read(role)


def lookup_page() -> None:
    """Used when the model did not pass its publication check: published percentiles only."""
    st.info("Mô hình ước lượng chưa đạt điều kiện đăng, nên trang này chỉ tra số từ tin thật.")
    slot = st.container()
    role = state.role_picker("Vị trí", ROLES)
    key = pick_experience()
    years = EXPERIENCE[key][0]
    cell = actual_cell(role, years)
    scope = f"Phạm vi: tin {role}, {EXPERIENCE[key][1].lower()}, 2025–2026, mọi nơi."
    with slot:
        if cell is None:
            layout.short_answer(
                [],
                f"Chưa đủ {data.MIN_N} tin có lương cho lựa chọn này.",
                "Hãy chọn mức kinh nghiệm hoặc vị trí khác ở ngay dưới.",
                scope,
            )
        else:
            layout.short_answer(
                [(money(cell["p25"], cell["p75"]), "triệu đồng/tháng, một nửa số tin ở giữa")],
                f"Trung vị: {fmt.number(cell['median'])} triệu.",
                f"Tính từ {fmt.count(cell['n'])} tin có lương. {ADVERTISED}",
                scope,
            )
    comparison(role, years, None)


st.title("Hồ sơ như bạn, tin ghi lương bao nhiêu?", anchor=False)
if data.document("model_metrics")["web_gate"]["passed"]:
    model_page()
else:
    lookup_page()
