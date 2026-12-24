"""Page 4, the landing page: which three skills to learn next for a role."""

import pandas as pd
import streamlit as st
from ui import charts, data, fmt, layout, state

from vnjobs import roadmap

HELD = "co"
QUICK_SKILLS = 12
# The first suggestion counts as settled when every sample profile kept it at least this often.
STABLE_SHARE = 0.8
NEARLY_ALL = 0.9
# Below this share after all the steps, the page says that three skills are not enough.
FEW_REACHED = 0.1
FITS = "“Đáp ứng” một tin = bạn có ít nhất 60% kỹ năng mà tin đó nhắc tới."


def recommend(role: str, held: list[str]) -> roadmap.Roadmap:
    postings = data.parquet("roadmap_postings")
    catalog = data.table("skill_catalog")
    try:
        return roadmap.recommend(postings, catalog, held, role)
    except (ValueError, TypeError) as error:  # the two published files disagree
        raise data.DataUnavailable("roadmap_postings") from error


def popular(role: str) -> list[str]:
    """The role's most mentioned skills, offered first."""
    frame = data.table("skills_by_role")
    for group in (role, data.ALL_ROLES):
        rows = frame[(frame["group"] == group) & ~frame["is_generic"]]
        if not rows.empty:
            break
    return rows.sort_values("rank")["skill"].head(QUICK_SKILLS).tolist()


def skill_picker(role: str) -> list[str]:
    catalog = data.table("skill_catalog")
    learnable = sorted(catalog.loc[~catalog["is_generic"], "skill"])
    quick = [skill for skill in popular(role) if skill in learnable]
    others = [skill for skill in learnable if skill not in quick]
    return state.url_split_choices(
        HELD,
        quick,
        others,
        ("Tick kỹ năng bạn đã có", "Kỹ năng khác (gõ tên để tìm)"),
        "Ví dụ: C++, Docker",
    )


def stability(role: str, column: str = "share_same_first") -> float | None:
    """Lowest share, over the sample profiles, of resamples keeping the first suggestion.

    With ``share_same_set``, of resamples keeping all three skills.
    """
    frame = data.table("roadmap_stability")
    rows = frame[frame["role"] == role]
    return None if rows.empty else float(rows[column].min())


def is_settled(role: str) -> bool:
    lowest = stability(role)
    return lowest is not None and lowest >= STABLE_SHARE


def step_note(step: roadmap.Step) -> str:
    if step.new_matches == 0:
        return f"bước đệm: vẫn {fmt.count(step.matches_after)} tin"
    return f"đáp ứng {fmt.count(step.matches_after)} tin"


def answer(role: str, result: roadmap.Roadmap) -> None:
    if result.status == roadmap.TOO_FEW_POSTINGS:
        layout.short_answer(
            [(fmt.count(result.n_postings), f"tin {role} đủ thông tin để xét")],
            f"Chưa đủ tin để gợi ý cho {role}.",
            f"Cần ít nhất {roadmap.MIN_POSTINGS} tin. Hãy chọn một vị trí khác ở ngay dưới, "
            "ví dụ Data Analyst hoặc Data Engineer.",
            "Chỉ xét tin 2025–2026 nhắc từ 3 kỹ năng trở lên.",
        )
        return
    total = fmt.count(result.n_postings)
    scope = f"Tính trên {total} tin {role} 2025–2026 nhắc từ 3 kỹ năng trở lên."
    if result.status == roadmap.NOTHING_TO_ADD:
        layout.short_answer(
            [(f"{fmt.count(result.n_matched)}/{total}", f"tin {role} bạn đã đáp ứng")],
            "Không còn kỹ năng nào trong danh sách mở thêm tin cho bạn.",
            f"{FITS} Bước tiếp: làm một dự án cho thấy bạn dùng được các kỹ năng đã có, rồi đọc "
            "kỹ yêu cầu của từng tin.",
            scope,
        )
        return
    detail = f"{FITS} Đây là mô phỏng trên tin tuyển dụng, **không phải xác suất trúng tuyển**."
    if not is_settled(role):
        detail += f" Với {role}, hãy coi đây là **một trong vài lựa chọn gần ngang nhau**."
    reached = result.steps[-1].matches_after
    if len(result.steps) == roadmap.STEPS and reached < FEW_REACHED * result.n_postings:
        detail += (
            " Ba kỹ năng **chưa đủ** cho nghề này vì tin thường đòi nhiều kỹ năng hơn. Đây là "
            "những kỹ năng nên đi trước; số tin tăng dần khi bạn học tiếp."
        )
    layout.path_answer(
        [(step.skill, step_note(step)) for step in result.steps],
        f"Đáp ứng {fmt.count(result.steps[-1].matches_after)}/{total} tin {role} sau "
        f"{len(result.steps)} bước (hiện tại {fmt.count(result.n_matched)}).",
        detail,
        scope,
    )


def path_names(result: roadmap.Roadmap) -> str:
    return " → ".join(step.skill for step in result.steps)


def steps_figure(role: str, result: roadmap.Roadmap) -> None:
    st.header("Đường đi từng bước", anchor=False)
    st.markdown(
        "Ba kỹ năng là **một đường nối tiếp**, không phải ba lựa chọn: bước sau được chọn khi "
        "bạn đã có bước trước."
    )
    st.markdown(
        "Mỗi bước chọn kỹ năng mở thêm nhiều tin nhất, nếu mở được ít nhất "
        f"{fmt.pct(roadmap.MIN_GAIN_SHARE, 0)} số tin được xét. Ít hơn thế thì chỉ vài tin "
        "quyết định, nên chọn kỹ năng đưa bạn đến gần ngưỡng 60% ở nhiều tin nhất."
    )
    if any(step.new_matches == 0 for step in result.steps):
        st.markdown(
            "**Bước đệm** là kỹ năng học xong chưa mở thêm tin nào, nhưng đưa bạn đến gần "
            "ngưỡng 60% để các bước sau mở được tin."
        )
    now, end = result.n_matched, result.steps[-1].matches_after
    change = f"đi từ {fmt.count(now)} lên {fmt.count(end)}" if end > now else "chưa tăng"
    names = [step.skill for step in result.steps]
    counts = [now, *(step.matches_after for step in result.steps)]
    labels = ["Hiện tại", f"Học {names[0]}", *(f"Thêm {name}" for name in names[1:])]
    shown = pd.DataFrame(
        {
            "Bước": labels,
            "Tin đáp ứng": [fmt.count(v) for v in counts],
            "Mở thêm": ["", *(fmt.count(step.new_matches) for step in result.steps)],
            "Tin nhắc kỹ năng": ["", *(fmt.count(step.mentions) for step in result.steps)],
        }
    )
    total = result.n_postings
    layout.figure(
        f"Học {path_names(result)}: số tin {role} đáp ứng {change} (n = {fmt.count(total)})",
        f"Số tin đáp ứng sau mỗi bước, trên {fmt.count(total)} tin được xét (thanh xám).",
        charts.ranked_bars(
            [*labels, "Tất cả tin được xét"],
            [*counts, total],
            [fmt.count(v) for v in (*counts, total)],
            colors=[charts.GREY] + [charts.BLUE] * len(names) + [charts.GRID],
        ),
        shown,
    )


def limits(role: str) -> None:
    st.header("Gợi ý này đáng tin đến đâu?", anchor=False)
    lowest = stability(role)
    if lowest is not None:
        lead = (
            f"**Gợi ý đầu tiên cho {role} khá ổn định.**"
            if is_settled(role)
            else f"**Gợi ý cho {role} chưa vững.**"
        )
        whole = stability(role, "share_same_set")
        st.markdown(
            f"{lead} Chúng tôi thử lấy mẫu lại tin nhiều lần với 5 hồ sơ mẫu (có thể khác hồ sơ "
            f"của bạn). Ở mức thấp nhất, kỹ năng đầu tiên giữ nguyên {fmt.pct(lowest, 0)} số "
            f"lần, còn cả ba kỹ năng giữ nguyên {fmt.pct(whole, 0)} số lần."
        )
    st.markdown(
        "- Tin viết “Power BI hoặc Tableau” bị tính như cần **cả hai**. Nếu bạn đã có một công "
        "cụ, công cụ thay thế có thể không cần học.\n"
        "- Phần lớn tin đến từ **một nhóm nguồn**, nên gợi ý chủ yếu phản ánh cách nhóm đó viết "
        "tin.\n"
        "- Chỉ đếm kỹ năng chuyên môn được nhắc tới. Tin không nói cần giỏi đến đâu."
    )


def body() -> None:
    slot = st.container()
    role = state.role_picker("Bạn muốn làm", roadmap.ROLES)
    held = skill_picker(role)
    result = recommend(role, held)
    with slot:
        answer(role, result)
    if result.status == roadmap.TOO_FEW_POSTINGS:
        return
    if result.steps:
        # On a phone the answer has scrolled away by the time a skill is ticked.
        st.caption(f"Gợi ý đang hiện ở đầu trang: {path_names(result)}.")
    if result.n_matched >= NEARLY_ALL * result.n_postings:
        st.info(
            f"Bạn đã đáp ứng gần hết tin {role} được xét. Học thêm không mở được nhiều tin; "
            "nên làm dự án cho thấy bạn dùng được những gì đã có."
        )
    if result.steps:
        steps_figure(role, result)
    limits(role)


st.title("Nên học kỹ năng gì tiếp theo?", anchor=False)
body()
