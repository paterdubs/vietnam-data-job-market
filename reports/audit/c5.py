"""reports/results/c5_notes.md: pay associated with a skill (log salary regressions)."""

from __future__ import annotations

import checks as c
import numpy as np
import pandas as pd
from common import BANDS, PUBLISHED, D, clusters, pct_ci, weights

DOC = "reports/results/c5_notes.md"
CITY = ("Hà Nội", "TP. Hồ Chí Minh")
ROLE_REF = "Data Analyst"


def sample(require_text: bool = True):
    a = D.ai
    keep = a["pay_ok"] & (a["has_req"] if require_text else True)
    return a[keep].reset_index(drop=True), D.skills[keep.to_numpy()].reset_index(drop=True)


def specific(s: pd.DataFrame) -> pd.DataFrame:
    return s.drop(columns=D.skill_info.loc[D.skill_info["is_generic"], "skill"])


def controls(f: pd.DataFrame) -> np.ndarray:
    cols = [np.ones(len(f))]
    cols += [(f["role"] == r).to_numpy(float) for r in sorted(f["role"].unique()) if r != ROLE_REF]
    cols += [
        (f["band"] == b).to_numpy(float)
        for b in [*BANDS, "không rõ"]
        if b != BANDS[2] and (f["band"] == b).any()
    ]
    pv = D.prov[D.prov["id"].isin(f["id"])]
    share = {
        n: f["id"].map(pv[pv["province"] == n].groupby("id")["weight"].sum()).fillna(0)
        for n in CITY
    }
    cols += [share[CITY[1]].to_numpy(), (1 - share[CITY[0]] - share[CITY[1]]).to_numpy()]
    cols += [(f["year"] == 2026).to_numpy(float)]
    cols += [(f["grp"] == g).to_numpy(float) for g in ("A", "B") if (f["grp"] == g).any()]
    return np.column_stack(cols)


def effect(x: np.ndarray, y: np.ndarray, w=None) -> float:
    """exp(b) - 1 (percent) of the last column."""
    if w is not None:
        r = np.sqrt(w)
        x, y = x * r[:, None], y * r
    return 100 * (np.exp(np.linalg.lstsq(x, y, rcond=None)[0][-1]) - 1)


def estimates(f, s, skill, mode):
    """Design matrix for one skill under 'raw', 'role' or 'full' control."""
    hit = s[skill].to_numpy(float)
    if mode == "raw":
        return np.column_stack([np.ones(len(f)), hit])
    if mode == "role":
        cols = [np.ones(len(f))]
        cols += [
            (f["role"] == r).to_numpy(float) for r in sorted(f["role"].unique()) if r != ROLE_REF
        ]
        return np.column_stack([*cols, hit])
    others = np.log1p(
        specific(s).sum(axis=1).to_numpy(float) - (hit if skill in specific(s) else 0)
    )
    return np.column_stack([controls(f), others, hit])


def eligible(s: pd.DataFrame, base=None) -> list[str]:
    m = specific(s if base is None else s[base])
    n = m.sum()
    return sorted(n[(n >= 30) & (len(m) - n >= 30)].index)


def bootstrap(f, x, y, reps=2000) -> np.ndarray:
    codes, n = clusters(f["cid"])
    w = weights(n, reps)
    return np.array([effect(x, y, w[codes, j].astype(float)) for j in range(reps)])


def premium() -> None:
    f, s = sample()
    y = np.log(f["pay"].to_numpy())
    c.num("C5.n", DOC, "Tin trong mẫu", "420", len(f))
    c.num("C5.companies", DOC, "Số công ty", "285", f["cid"].nunique())
    skills = eligible(s)
    c.num("C5.skills", DOC, "Số kỹ năng được xét", "40", len(skills))
    pub = pd.read_csv(PUBLISHED / "skills_premium.csv").set_index("skill")
    boot, raw_nonzero, full_nonzero, p = {}, 0, 0, {}
    for skill in skills:
        x = estimates(f, s, skill, "full")
        boot[skill] = bootstrap(f, x, y)
        lo, hi = pct_ci(boot[skill])
        full_nonzero += lo > 0 or hi < 0
        rlo, rhi = pct_ci(bootstrap(f, estimates(f, s, skill, "raw"), y, 2000))
        raw_nonzero += rlo > 0 or rhi < 0
        tail = min(np.mean(boot[skill] <= 0), np.mean(boot[skill] >= 0))
        p[skill] = min(1.0, max(2 * tail, 2 / (len(boot[skill]) + 1)))
    order = sorted(p, key=p.get)
    adjusted, running = {}, 1.0
    for rank in range(len(order), 0, -1):
        running = min(running, p[order[rank - 1]] * len(order) / rank)
        adjusted[order[rank - 1]] = running
    for name, pubv, got, tol in (("raw", 30, raw_nonzero, 2), ("full", 2, full_nonzero, 1)):
        c.add(
            f"C5.nonzero.{name}",
            DOC,
            f"Kỹ năng có khoảng không chứa 0 ({name})",
            str(pubv),
            str(got),
            f"±{tol}",
            c.MATCH if abs(got - pubv) <= tol else c.DIFF,
            "bootstrap",
        )
    c.num(
        "C5.sig",
        DOC,
        "Kỹ năng còn ý nghĩa sau hiệu chỉnh",
        "0",
        sum(v < 0.05 for v in adjusted.values()),
    )
    smallest = min(adjusted.values())
    c.add(
        "C5.minp",
        DOC,
        "p hiệu chỉnh nhỏ nhất",
        "0,416",
        round(smallest, 3),
        f"±{c.P_VALUE_TOLERANCE}",
        c.MATCH if abs(smallest - 0.416) <= c.P_VALUE_TOLERANCE else c.DIFF,
        "bootstrap",
    )
    rows = {
        "NLP": (69, "58,8", "32,2", "7,7", "59,3"),
        "LLM": (86, "52,1", "22,0", "2,0", "46,5"),
        "Kafka": (36, "55,3", "20,5", "−7,2", "37,2"),
        "Prompt Engineering": (30, "62,9", "19,0", "−2,4", "44,6"),
        "Oracle": (30, "33,8", "18,2", "−0,0", "40,9"),
        "MySQL": (48, "43,6", "18,1", "−6,1", "38,2"),
        "Fine-tuning": (48, "61,7", "17,9", "−8,8", "45,9"),
        "Git": (46, "48,4", "17,7", "−6,9", "41,2"),
        "PostgreSQL": (48, "49,3", "14,0", "−8,1", "31,7"),
        "Docker": (60, "60,7", "14,0", "−6,8", "35,9"),
        "Machine Learning": (147, "27,9", "5,2", "−12,2", "28,1"),
        "Python": (271, "33,1", "−0,0", "−12,7", "15,2"),
        "SQL": (202, "8,5", "−2,0", "−17,2", "14,3"),
        "AWS": (67, "36,2", "−7,4", "−21,9", "11,2"),
        "Power BI": (118, "−16,5", "−7,5", "−19,3", "4,6"),
        "Excel": (106, "−27,7", "−8,3", "−22,3", "6,4"),
    }
    for skill, (n, raw, full, lo, hi) in rows.items():
        c.num(f"C5.{skill}.n", DOC, f"{skill}: số tin có", str(n), int(s[skill].sum()))
        c.num(
            f"C5.{skill}.raw",
            DOC,
            f"{skill}: không kiểm soát",
            raw,
            effect(estimates(f, s, skill, "raw"), y),
        )
        c.num(
            f"C5.{skill}.full",
            DOC,
            f"{skill}: có kiểm soát",
            full,
            effect(estimates(f, s, skill, "full"), y),
        )
        c.interval(
            f"C5.{skill}.ci", DOC, f"{skill}: khoảng 95%", lo, hi, pct_ci(boot[skill]), "pct"
        )
    mism = sum(
        abs(effect(estimates(f, s, k, "full"), y) - 100 * pub.loc[k, "difference"]) > 0.05
        for k in skills
    )
    c.num(
        "C5.all40",
        "data/published/skills_premium.csv",
        "Số kỹ năng (trên 40) lệch ước lượng điểm có kiểm soát",
        "0",
        mism,
    )
    narrative(f, s, y)


def narrative(f, s, y) -> None:
    for skill, a, b in (
        ("Deep Learning", "20,2", "3,8"),
        ("Computer Vision", "22,2", "8,5"),
        ("scikit-learn", "24,6", "8,0"),
    ):
        c.nums(
            f"C5.drop.{skill}",
            DOC,
            f"{skill}: không kiểm soát, chỉ giữ vị trí",
            [a, b],
            [effect(estimates(f, s, skill, mode), y) for mode in ("raw", "role")],
        )
    c.num(
        "C5.py.role",
        DOC,
        "Python khi giữ vị trí",
        "22,6",
        effect(estimates(f, s, "Python", "role"), y),
    )
    count = specific(s).sum(axis=1).to_numpy(float)
    x = np.column_stack([controls(f), np.log1p(count)])
    b = np.linalg.lstsq(x, y, rcond=None)[0][-1]
    c.num(
        "C5.list",
        DOC,
        "Tin 12 kỹ năng so với tin 4 kỹ năng (%)",
        "10,7",
        100 * (np.exp(b * np.log(13 / 5)) - 1),
    )
    skills = eligible(s)
    others = specific(s).drop(columns=skills).sum(axis=1).to_numpy(float)
    joint = np.column_stack([controls(f), np.log1p(others), s[skills].to_numpy(float)])
    vif = {}
    for i, skill in enumerate(skills):
        col = joint.shape[1] - len(skills) + i
        rest = np.delete(joint, col, axis=1)
        resid = joint[:, col] - rest @ np.linalg.lstsq(rest, joint[:, col], rcond=None)[0]
        vif[skill] = np.var(joint[:, col]) / np.var(resid)
    note = "cách hiểu: hồi quy chung, độ dài danh sách tính trên kỹ năng còn lại"
    c.num("C5.vif.pytorch", DOC, "VIF PyTorch", "9,9", vif["PyTorch"], note)
    c.num("C5.vif.tf", DOC, "VIF TensorFlow", "9,3", vif["TensorFlow"], note)
    c.num("C5.vif.over5", DOC, "Số kỹ năng VIF trên 5", "4", sum(v > 5 for v in vif.values()))
    for role, n, k in (("Data Analyst", "155", 5), ("AI/ML Engineer", "162", 15)):
        m = (f["role"] == role).to_numpy()
        g, t = f[m].reset_index(drop=True), s[m].reset_index(drop=True)
        c.num(f"C5.{role[:4]}.n", DOC, f"n trong riêng {role}", n, len(g))
        c.num(f"C5.{role[:4]}.k", DOC, f"Số kỹ năng xét được, {role}", str(k), len(eligible(t)))
        if role == "Data Analyst":
            x = estimates(g, t, "Python", "full")
            yy = np.log(g["pay"].to_numpy())
            c.num("C5.DA.python", DOC, "Python trong riêng Data Analyst", "18,7", effect(x, yy))
            c.interval(
                "C5.DA.python.ci", DOC, "Khoảng", "1,1", "41,0", pct_ci(bootstrap(g, x, yy)), "pct"
            )
    g, t = sample(require_text=False)
    c.num("C5.noreq.n", DOC, "Thêm tin thiếu yêu cầu: n", "503", len(g))
    c.skipped(
        "C5.sim",
        DOC,
        "Bảng kiểm tra bằng lương mô phỏng (7 dòng)",
        "93,7%; 5,0%; 12,2%; 97,8%; 6,2%; 39,8%; 10,0%",
        "mô phỏng cần mã sinh dữ liệu; chưa viết lại",
    )
    c.skipped(
        "C5.stability",
        DOC,
        "Số cách tính lại mà NLP/LLM giữ dấu và khoảng (8/6, 8/5); "
        "6 khoảng không chứa 0 khi thêm tin thiếu yêu cầu",
        "8; 6; 8; 5; 6",
        "kịch bản không được mô tả đủ trong tài liệu",
    )
