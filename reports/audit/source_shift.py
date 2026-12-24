"""reports/source_shift.md."""

from __future__ import annotations

import checks as c
import numpy as np
import pandas as pd
from common import (
    BANDS,
    RAW,
    D,
    boot_diff_ci,
    boot_quantile,
    boot_share_ci,
    boot_sums,
    pct_ci,
    share,
    wilson,
)

DOC = "reports/source_shift.md"
RATE = 1e4


def mix() -> None:
    p = D.p
    rows = {
        2022: ("103.948", ["80,7", "19,1", "0,3"]),
        2023: ("117.337", ["99,5", "0,4", "0,04"]),
        2024: ("141.722", ["99,9", "0,07", "0,01"]),
        2025: ("145.278", ["97,7", "0,06", "2,3"]),
        2026: ("46.378", ["13,3", "40,3", "46,3"]),
    }
    for y, (n, shares) in rows.items():
        r = p[p["year"] == y]
        c.num(f"SS.mix.{y}.n", DOC, f"Số tin {y}", n, len(r))
        c.nums(
            f"SS.mix.{y}",
            DOC,
            f"Tỷ trọng A, B, C năm {y}",
            shares,
            [share(r["grp"] == g) for g in "ABC"],
        )
    raw = D.raw
    c.num(
        "SS.mix.raw2026A",
        DOC,
        "A năm 2026 trước khử trùng (%)",
        "13,3",
        share(raw.loc[raw["year"] == 2026, "grp"] == "A"),
    )


def per10k(frame: pd.DataFrame) -> float:
    return RATE * frame["data_ai"].mean()


def rate_ci(frame: pd.DataFrame) -> tuple[float, float]:
    lo, hi = boot_share_ci(frame["cid"], frame["data_ai"])
    return lo * 100, hi * 100


def change_ci(frame: pd.DataFrame, y0: int, y1: int) -> tuple[float, float]:
    f = frame[frame["year"].isin([y0, y1])]
    lo, hi = boot_diff_ci(f["cid"], f["data_ai"], f["year"] == y1, f["data_ai"], f["year"] == y0)
    return lo * 100, hi * 100


def two_ways() -> None:
    p = D.p
    a = p[p["grp"] == "A"]
    table = {
        2022: (("65", "103.948", "6,3", "4,5", "8,1"), ("53", "83.841", "6,3", "4,4", "8,4")),
        2023: (("72", "117.337", "6,1", "4,4", "8,2"), ("72", "116.807", "6,2", "4,4", "8,2")),
        2024: (("126", "141.722", "8,9", "6,8", "11,1"), ("125", "141.603", "8,8", "6,7", "11,0")),
        2025: (
            ("343", "145.278", "23,6", "19,5", "28,7"),
            ("155", "141.908", "10,9", "7,9", "14,7"),
        ),
        2026: (("670", "46.378", "144,5", "120,6", "169,2"), ("3", "6.191", "4,8", "0,0", "11,3")),
    }
    for y, cells in table.items():
        for label, frame, (k, n, rate, lo, hi) in zip(("gop", "A"), (p, a), cells, strict=True):
            f = frame[frame["year"] == y]
            code = f"SS.rate.{y}.{label}"
            c.num(f"{code}.k", DOC, f"Tin Data/AI {y} ({label})", k, int(f["data_ai"].sum()))
            c.num(f"{code}.n", DOC, f"Số tin {y} ({label})", n, len(f))
            c.num(f"{code}.r", DOC, f"Trên 10.000, {y} ({label})", rate, per10k(f))
            c.interval(f"{code}.ci", DOC, f"Khoảng, {y} ({label})", lo, hi, rate_ci(f), "rate")
    ratio = lambda f, y: per10k(f[f["year"] == y]) / per10k(f[f["year"] == 2022])  # noqa: E731
    c.num("SS.ratio.gop", DOC, "Gộp 2025/2022 (lần)", "3,8", ratio(p, 2025))
    c.num("SS.ratio.A", DOC, "A 2025/2022 (lần)", "1,7", ratio(a, 2025))
    c.num(
        "SS.change.A",
        DOC,
        "Mức tăng trong A 2022–2025",
        "4,6",
        per10k(a[a["year"] == 2025]) - per10k(a[a["year"] == 2022]),
    )
    c.interval(
        "SS.change.A.ci",
        DOC,
        "Khoảng mức tăng trong A",
        "0,8",
        "8,9",
        change_ci(a, 2022, 2025),
        "rate",
    )


def kitagawa(frame: pd.DataFrame, y0: int, y1: int):
    groups = sorted(frame["grp"].unique())
    stats = []
    for y in (y0, y1):
        f = frame[frame["year"] == y]
        w = np.array([np.mean(f["grp"] == g) for g in groups])
        r = np.array([RATE * f.loc[f["grp"] == g, "data_ai"].mean() for g in groups])
        stats.append((w, np.nan_to_num(r)))
    (w0, r0), (w1, r1) = stats
    return groups, w0, r0, w1, r1


def decomposition_ci(frame: pd.DataFrame, y0: int, y1: int):
    f = frame[frame["year"].isin([y0, y1])]
    groups = sorted(f["grp"].unique())
    cols = []
    for y in (y0, y1):
        for g in groups:
            m = ((f["year"] == y) & (f["grp"] == g)).to_numpy(float)
            cols += [m, m * f["data_ai"].to_numpy(float)]
    s = boot_sums(f["cid"], np.column_stack(cols))
    k = len(groups)
    n0, d0 = s[:, 0 : 2 * k : 2], s[:, 1 : 2 * k : 2]
    n1, d1 = s[:, 2 * k :: 2], s[:, 2 * k + 1 :: 2]
    w0, w1 = n0 / n0.sum(1, keepdims=True), n1 / n1.sum(1, keepdims=True)
    r0, r1 = RATE * d0 / np.maximum(n0, 1), RATE * d1 / np.maximum(n1, 1)
    comp = ((w1 - w0) * (r0 + r1) / 2).sum(1)
    within = ((r1 - r0) * (w0 + w1) / 2).sum(1)
    return pct_ci(comp + within), pct_ci(comp), pct_ci(within)


def decomposition() -> None:
    p = D.p
    table = {
        (2022, 2025): (
            ("17,4", "12,7", "22,6"),
            ("7,3", "5,6", "9,6"),
            ("10,1", "5,7", "14,8"),
            ["4,1", "−0,5", "6,5"],
        ),
        (2022, 2026): (
            ("138,2", "114,4", "163,1"),
            ("82,9", "59,1", "124,0"),
            ("55,3", "12,1", "79,7"),
            ["−0,7", "0,1", "55,9"],
        ),
    }
    for (y0, y1), (total, comp, within, by_group) in table.items():
        _, w0, r0, w1, r1 = kitagawa(p, y0, y1)
        parts = (w1 - w0) * (r0 + r1) / 2, (r1 - r0) * (w0 + w1) / 2
        values = (parts[0].sum() + parts[1].sum(), parts[0].sum(), parts[1].sum())
        cis = decomposition_ci(p, y0, y1)
        for name, (pub, lo, hi), val, ci in zip(
            ("tong", "cocau", "trongnguon"), (total, comp, within), values, cis, strict=True
        ):
            code = f"SS.dec.{y1}.{name}"
            c.num(code, DOC, f"Tách mức tăng 2022–{y1}: {name}", pub, val)
            c.interval(f"{code}.ci", DOC, f"Khoảng, {name} 2022–{y1}", lo, hi, ci, "rate")
        c.nums(
            f"SS.dec.{y1}.abc", DOC, f"Phần trong nguồn A/B/C 2022–{y1}", by_group, list(parts[1])
        )
    base = p[(p["year"] == 2022) & (p["grp"] == "C")]
    c.num("SS.C2022.k", DOC, "C năm 2022: tin Data/AI", "2", int(base["data_ai"].sum()))
    c.num("SS.C2022.n", DOC, "C năm 2022: số tin", "303", len(base))
    c.num(
        "SS.C2022.co",
        DOC,
        "C năm 2022: số công ty có tin Data/AI",
        "1",
        base.loc[base["data_ai"], "cid"].nunique(),
    )
    anchors = {}
    for y1 in (2025, 2026):
        _, w0, r0, w1, r1 = kitagawa(p, 2022, y1)
        comp0, comp1 = ((w1 - w0) * r0).sum(), ((w1 - w0) * r1).sum()
        in0, in1 = ((r1 - r0) * w0).sum(), ((r1 - r0) * w1).sum()
        anchors[y1] = (comp0, comp1, in0, in1, ((w1 - w0) * (r1 - r0)).sum())
    comp0, comp1, in0, in1, inter = anchors[2026]
    c.nums(
        "SS.anchor.first",
        DOC,
        "Mốc năm đầu 2022–2026: cơ cấu, trong nguồn, chung",
        ["27,2", "−0,4", "111,4"],
        [comp0, in0, inter],
    )
    c.nums(
        "SS.anchor.last",
        DOC,
        "Mốc năm cuối: cơ cấu, trong nguồn, chung",
        ["138,6", "111,0", "−111,4"],
        [comp1, in1, -inter],
    )
    comp0, comp1, in0, in1, _ = anchors[2025]
    c.nums(
        "SS.anchor25.comp",
        DOC,
        "Phần cơ cấu 2022–2025 theo mốc, thấp/cao",
        ["1,4", "13,1"],
        sorted([comp0, comp1]),
    )
    c.nums(
        "SS.anchor25.within",
        DOC,
        "Phần trong nguồn 2022–2025: ba cách",
        ["4,2", "10,1", "15,9"],
        [in0, (in0 + in1) / 2, in1],
    )
    b = p[p["grp"] == "B"]
    b22, b26 = b[b["year"] == 2022], b[b["year"] == 2026]
    c.nums(
        "SS.B", DOC, "Nhóm B: 2022, 2026 trên 10.000", ["5,0", "5,3"], [per10k(b22), per10k(b26)]
    )
    c.interval(
        "SS.B.ci", DOC, "Khoảng thay đổi trong B", "−4,7", "5,2", change_ci(b, 2022, 2026), "rate"
    )
    c.nums(
        "SS.B.k",
        DOC,
        "Tin Data/AI của B: 2022, 2026",
        ["10", "10"],
        [b22["data_ai"].sum(), b26["data_ai"].sum()],
    )
    for y, k, n, r in ((2025, "188", "3.281", "573,0"), (2026, "657", "21.495", "305,7")):
        f = p[(p["grp"] == "C") & (p["year"] == y)]
        c.num(f"SS.C.{y}.k", DOC, f"C {y}: tin Data/AI", k, int(f["data_ai"].sum()))
        c.num(f"SS.C.{y}.n", DOC, f"C {y}: số tin", n, len(f))
        c.num(f"SS.C.{y}.r", DOC, f"C {y}: trên 10.000", r, per10k(f))


def merged_ab() -> None:
    p = D.p
    ab = p[p["grp"].isin(["A", "B"])]
    r = lambda y: per10k(ab[ab["year"] == y])  # noqa: E731
    k = lambda y: int(ab.loc[ab["year"] == y, "data_ai"].sum())  # noqa: E731
    w = DOC + ", gộp A và B"
    c.nums(
        "SS.ab25",
        w,
        "A+B 2022, 2025, mức tăng",
        ["6,1", "10,9", "4,8"],
        [r(2022), r(2025), r(2025) - r(2022)],
    )
    c.nums("SS.ab25.k", w, "Tin Data/AI A+B 2022, 2025", ["63", "155"], [k(2022), k(2025)])
    c.interval("SS.ab25.ci", w, "Khoảng 2022–2025", "1,3", "8,9", change_ci(ab, 2022, 2025), "rate")
    c.nums(
        "SS.ab26",
        w,
        "A+B 2022, 2026, thay đổi",
        ["6,1", "5,2", "−0,9"],
        [r(2022), r(2026), r(2026) - r(2022)],
    )
    c.nums("SS.ab26.k", w, "Tin Data/AI A+B 2022, 2026", ["63", "13"], [k(2022), k(2026)])
    c.interval(
        "SS.ab26.ci", w, "Khoảng 2022–2026", "−4,1", "2,9", change_ci(ab, 2022, 2026), "rate"
    )
    q = p.assign(grp=p["grp"].replace({"B": "A"}))
    for y1, pub in ((2025, ["6,1", "11,2", "4,8", "6,5"]), (2026, ["83,0", "55,2"])):
        groups, w0, r0, w1, r1 = kitagawa(q, 2022, y1)
        comp = ((w1 - w0) * (r0 + r1) / 2).sum()
        within = (r1 - r0) * (w0 + w1) / 2
        got = [comp, within.sum()] + (list(within) if y1 == 2025 else [])
        c.nums(f"SS.ab.dec{y1}", w, f"Tách 2022–{y1} khi gộp A+B", pub, got)
    g = D.raw[D.raw["year"] == 2022]  # before de-duplication
    ga, gb = g[g["grp"] == "A"], g[g["grp"] == "B"]
    names = lambda f: set(f.loc[f["company"] != "", "company"])  # noqa: E731
    c.num("SS.overlap.b", w, "Công ty của B năm 2022", "8.652", len(names(gb)))
    c.num("SS.overlap.ab", w, "Trong đó có tin ở A", "5.945", len(names(ga) & names(gb)))
    pairs = lambda f: set(zip(f["company"], f["title"], strict=True))  # noqa: E731
    c.num("SS.overlap.pairs", w, "Cặp công ty–tiêu đề của B", "19.328", len(pairs(gb)))
    c.num("SS.overlap.pairs_a", w, "Trong đó có ở A", "3.091", len(pairs(ga) & pairs(gb)))
    full = lambda f: set(zip(f["company"], f["title"], f["desc_hash"], strict=True))  # noqa: E731
    c.num("SS.overlap.full", w, "Tin trùng hoàn toàn giữa A và B", "1", len(full(ga) & full(gb)))
    grp = D.raw.set_index("id")["grp"]
    pos = D.con.sql(f"select id, lower(trim(job_position)) pos from '{RAW}'").df()
    pos = pos.groupby(pos["id"].map(grp))["pos"].nunique()
    c.nums(
        "SS.positions",
        w,
        "Số cách ghi cấp bậc A, B, C",
        ["8", "7", "61"],
        [pos["A"], pos["B"], pos["C"]],
    )


def leave_one_out() -> None:
    p = D.p
    w = DOC + ", bỏ từng nhóm"
    t = p[p["year"].isin([2022, 2025])]
    scen = {
        "gop": t,
        "A": t[t["grp"] == "A"],
        "boA": t[t["grp"] != "A"],
        "boB": t[t["grp"] != "B"],
        "boC": t[t["grp"] != "C"],
    }

    def med(f, y, real=False):
        v = f.loc[(f["year"] == y) & f["pay_ok"], "pay"].median()
        return v / D.price[y] * 100 if real else v

    def diff_ci(f, real):
        f = f[f["pay_ok"]]
        v = f["pay"] / (f["year"].map(D.price) / 100 if real else 1)
        m25 = boot_quantile(f["cid"], v, keep=(f["year"] == 2025).to_numpy())
        m22 = boot_quantile(f["cid"], v, keep=(f["year"] == 2022).to_numpy())
        return pct_ci(m25 - m22)

    for name, real, pubs in (
        (
            "danhnghia",
            False,
            {"gop": ("11,0", "11,8", "0,4", "1,3"), "boA": ("11,0", "17,3", "5,7", "6,4")},
        ),
        (
            "thuc",
            True,
            {"gop": ("11,0", "10,7", "−0,6", "0,1"), "boA": ("11,0", "15,7", "4,1", "4,7")},
        ),
    ):
        for s, (v0, v1, lo, hi) in pubs.items():
            code = f"SS.loo.{name}.{s}"
            c.num(f"{code}.2022", w, f"Trung vị {name} {s} 2022", v0, med(scen[s], 2022, real))
            c.num(f"{code}.2025", w, f"Trung vị {name} {s} 2025", v1, med(scen[s], 2025, real))
            c.interval(
                f"{code}.ci",
                w,
                f"Khoảng thay đổi {name} {s} (triệu)",
                lo,
                hi,
                diff_ci(scen[s], real),
                "money",
            )

    def flag(f, kind):
        if kind == "field":
            return f["entry_from_experience"]
        if kind == "full":
            return f["is_entry_level"]
        return f["salary_status"] == "ok"

    for code, kind, s, pub, ci in (
        ("field.gop", "field", "gop", ("8,3", "0,6"), None),
        ("field.boB", "field", "boB", ("0,0", "0,6"), ("0,5", "0,6")),
        ("full.gop", "full", "gop", ("20,2", "15,9"), ("−6,8", "−1,3")),
        ("full.A", "full", "A", ("14,2", "15,7"), ("−1,0", "4,6")),
        ("doc.gop", "disc", "gop", ("99,7", "96,7"), ("−3,5", "−2,6")),
        ("doc.A", "disc", "A", ("99,7", "97,6"), ("−2,5", "−1,7")),
    ):
        f = scen[s]
        hit = flag(f, kind)
        c.nums(
            f"SS.loo.{code}",
            w,
            f"Tỷ lệ {kind} {s}: 2022, 2025 (%)",
            list(pub),
            [share(hit[f["year"] == y]) for y in (2022, 2025)],
        )
        if ci:
            got = boot_diff_ci(f["cid"], hit, f["year"] == 2025, hit, f["year"] == 2022)
            c.interval(
                f"SS.loo.{code}.ci", w, f"Khoảng thay đổi {kind} {s} (điểm %)", *ci, got, "pct"
            )
    sizes = [int((p["year"] == y).sum()) for y in (2022, 2025)]
    c.nums("SS.loo.n.gop", w, "Cỡ mẫu gộp 2022, 2025", ["103.948", "145.278"], sizes)
    for code, s, pub in (("gop", "gop", ["103.337", "140.473"]), ("A", "A", ["83.606", "138.564"])):
        f = scen[s]
        c.nums(
            f"SS.loo.npay.{code}",
            w,
            f"Tin có lương {code} 2022, 2025",
            pub,
            [int(((f["year"] == y) & f["pay_ok"]).sum()) for y in (2022, 2025)],
        )
    f = scen["boA"]
    c.nums(
        "SS.loo.n.boA",
        w,
        "Bỏ A: cỡ mẫu 2022, 2025",
        ["20.107", "3.370"],
        [int((f["year"] == y).sum()) for y in (2022, 2025)],
    )
    rankings()


def rankings() -> None:
    p = D.p
    w = DOC + ", thứ hạng 2022–2025"
    t = p[p["year"] <= 2025]
    r = t[t["pay_ok"]]
    for band, pub, n, lo, hi in (
        (BANDS[0], "9,8", "9.263", "8,9", "10,5"),
        (BANDS[4], "17,1", "47.038", "16,7", "17,3"),
    ):
        f = r[r["band"] == band]
        code = f"SS.rank.{band[:2]}"
        c.num(code, w, f"Trung vị gộp, {band}", pub, f["pay"].median())
        c.num(f"{code}.n", w, f"n, {band}", n, len(f))
        c.interval(
            f"{code}.ci",
            w,
            f"Khoảng, {band}",
            lo,
            hi,
            pct_ci(boot_quantile(f["cid"], f["pay"])),
            "money",
        )
    nb = r[r["grp"] != "B"]
    for band, pub, n, lo, hi in (
        (BANDS[0], "12,2", "417", "10,0", "12,2"),
        (BANDS[1], "9,8", "129.439", "9,5", "10,2"),
    ):
        f = nb[nb["band"] == band]
        code = f"SS.rank.boB.{band[:2]}"
        c.num(code, w, f"Bỏ B, trung vị {band}", pub, f["pay"].median())
        c.num(f"{code}.n", w, f"Bỏ B, n {band}", n, len(f))
        c.interval(
            f"{code}.ci",
            w,
            f"Bỏ B, khoảng {band}",
            lo,
            hi,
            pct_ci(boot_quantile(f["cid"], f["pay"])),
            "money",
        )
    pv = D.prov[D.prov["province"] != "unknown"]

    def provinces(frame):
        m = pv.merge(frame[["id", "cid"]], on="id")
        tot = m.groupby("province")["weight"].sum().sort_values(ascending=False)
        return m, tot / len(frame) * 100, tot

    for frame, mode in ((t, None), (t[t["grp"] != "A"], "drop")):
        m, shares, tot = provinces(frame)
        if mode is None:
            alt = tot / tot.sum() * 100
            names = ["TP. Hồ Chí Minh", "Hà Nội", "Đồng Nai", "Tây Ninh", "Đà Nẵng"]
            c.text(
                "SS.rank.prov.order",
                w,
                "Năm tỉnh đầu",
                ", ".join(names),
                ", ".join(shares.index[:5]),
            )
            c.num("SS.rank.prov.n", w, "n của bảng tỉnh", "508.285", len(frame))
            for name, pub in zip(names, ("56,0", "26,2", "2,2", "2,0", "1,9"), strict=True):
                c.num(
                    f"SS.rank.prov.{name}",
                    w,
                    f"Tỷ trọng {name} (mọi tin)",
                    pub,
                    shares[name],
                    f"nếu bỏ tin không rõ tỉnh khỏi mẫu số: {alt[name]:.1f}%",
                )
        else:
            c.num("SS.rank.prov.boA.n", w, "Bỏ A: n", "24.126", len(frame))
            c.text(
                "SS.rank.prov.boA.top",
                w,
                "Bỏ A: Bắc Ninh vào top 5, Tây Ninh ra",
                "True",
                str("Bắc Ninh" in shares.index[:5] and "Tây Ninh" not in shares.index[:5]),
            )
    _ = wilson
