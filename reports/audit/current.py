"""Current-state rows of source_shift.md and the figures of fresher_data_2026.md."""

from __future__ import annotations

import checks as c
import numpy as np
from common import BANDS, D, boot_diff_ci, boot_quantile, boot_share_ci, pct_ci, share, wilson

SS = "reports/source_shift.md, Data/AI hiện nay"
F = "reports/fresher_data_2026.md"


def leave_one_out_current() -> None:
    a, s = D.ai, D.skills
    base = a["has_req"].to_numpy()
    for skill, pub, lo, hi in (
        ("Python", "67,4", "64,2", "70,5"),
        ("SQL", "52,1", "48,7", "55,4"),
        ("AI", "49,1", "45,8", "52,5"),
        ("Machine Learning", "43,4", "40,1", "46,8"),
        ("Power BI", "29,5", "26,5", "32,7"),
    ):
        c.num(f"SC.top.{skill}", SS, f"{skill} (%)", pub, share(s[skill][base]))
        c.nums(
            f"SC.top.{skill}.w",
            SS,
            f"Wilson {skill}",
            [lo, hi],
            list(wilson(s[skill][base].sum(), base.sum())),
        )
    c.num("SC.top.n", SS, "n có yêu cầu", "847", int(base.sum()))
    order = s[base].sum().sort_values(ascending=False, kind="stable")
    c.text(
        "SC.top.order",
        SS,
        "Năm kỹ năng đầu (tính cả AI)",
        "Python, SQL, AI, Machine Learning, Power BI",
        ", ".join(order.index[:5]),
    )
    noc = base & (a["grp"] != "C").to_numpy()
    c.num("SC.top.boC.n", SS, "Bỏ C: n", "167", int(noc.sum()))
    c.num("SC.top.boC.excel", SS, "Bỏ C: Excel", "29,9", share(s["Excel"][noc]))
    c.nums(
        "SC.top.boC.excel.w",
        SS,
        "Wilson Excel",
        ["23,5", "37,3"],
        list(wilson(s["Excel"][noc].sum(), noc.sum())),
    )
    for role, pub, lo, hi in (
        ("Data Analyst", "34,9", "32,1", "37,9"),
        ("AI/ML Engineer", "34,8", "32,0", "37,8"),
    ):
        k = int((a["role"] == role).sum())
        c.num(f"SC.role.{role}", SS, f"Phần {role}", pub, 100 * k / len(a))
        c.nums(f"SC.role.{role}.w", SS, "Wilson", [lo, hi], list(wilson(k, len(a))))
    c.num("SC.role.n", SS, "n", "1.013", len(a))
    for role, med, lo, hi, n in (
        ("AI/ML Engineer", "24,5", "21,2", "30,0", "195"),
        ("Data Engineer", "24,5", "22,4", "25,5", "74"),
        ("Data Analyst", "17,3", "15,5", "19,2", "184"),
    ):
        f = a[(a["role"] == role) & a["pay_ok"]]
        code = f"SC.pay.{role}"
        c.num(code, SS, f"Trung vị {role}", med, f["pay"].median())
        c.num(f"{code}.n", SS, "n", n, len(f))
        c.interval(
            f"{code}.ci",
            SS,
            f"Khoảng {role}",
            lo,
            hi,
            pct_ci(boot_quantile(f["cid"], f["pay"], reps=10000)),
            "money",
            "bootstrap 10.000 lần",
        )
    f = a[(a["grp"] != "C") & a["pay_ok"]]
    for role, med, n in (("AI/ML Engineer", "17,3", "50"), ("Data Analyst", "15,0", "66")):
        g = f[f["role"] == role]
        c.num(f"SC.pay.boC.{role}", SS, f"Bỏ C: {role}", med, g["pay"].median())
        c.num(f"SC.pay.boC.{role}.n", SS, "n", n, len(g))
    market = D.p[D.p["current"]]
    for key, drop, ai_pub, all_pub in (
        ("all", None, "29,3", "22,8"),
        ("boA", "A", "32,7", "46,8"),
        ("boC", "C", "12,5", "19,2"),
    ):
        f = market if drop is None else market[market["grp"] != drop]
        c.num(
            f"SC.entry.{key}.ai",
            SS,
            f"Người mới Data/AI, {key}",
            ai_pub,
            share(f.loc[f["data_ai"], "is_entry_level"]),
        )
        c.num(
            f"SC.entry.{key}.all",
            SS,
            f"Người mới toàn thị trường, {key}",
            all_pub,
            share(f["is_entry_level"]),
        )
    c.num("SC.entry.boC.n", SS, "Bỏ C: tin Data/AI", "168", int((a["grp"] != "C").sum()))
    ci = boot_diff_ci(
        market["cid"],
        market["is_entry_level"],
        market["data_ai"],
        market["is_entry_level"],
        np.ones(len(market)),
    )
    c.interval(
        "SC.entry.ci", SS, "Khoảng chênh Data/AI − toàn thị trường", "2,2", "11,1", ci, "pct"
    )


def fresher_figures() -> None:
    a, s = D.ai, D.skills
    da = (a["role"] == "Data Analyst").to_numpy()
    base = da & a["has_req"].to_numpy()
    c.num("F.total", F, "Tin Data/AI", "1.013", len(a))
    c.num("F.da.req", F, "Tin DA có yêu cầu", "294", int(base.sum()))
    for skill, pub, lo, hi in (
        ("SQL", "66,0", "59,9", "71,9"),
        ("Power BI", "58,8", "52,5", "65,6"),
        ("Excel", "54,4", "48,3", "60,4"),
        ("Python", "43,9", "37,9", "50,4"),
        ("Tableau", "39,8", "33,3", "46,3"),
    ):
        c.num(f"F.sk.{skill}", F, f"DA nhắc {skill}", pub, share(s[skill][base]))
        c.interval(
            f"F.sk.{skill}.ci",
            F,
            f"Khoảng {skill}",
            lo,
            hi,
            boot_share_ci(a["cid"], s[skill], base),
            "pct",
        )
    for role, n, rows in (
        (
            "AI/ML Engineer",
            "296",
            [("Python", "84,8", "79,7", "89,7"), ("Machine Learning", "70,6", "63,1", "78,2")],
        ),
        (
            "Data Engineer",
            "130",
            [
                ("SQL", "86,9", "80,0", "92,9"),
                ("Python", "80,0", "71,9", "87,2"),
                ("ETL", "69,2", "60,3", "78,3"),
            ],
        ),
    ):
        b = (a["role"] == role).to_numpy() & a["has_req"].to_numpy()
        c.num(f"F.{role[:6]}.n", F, f"n {role}", n, int(b.sum()))
        for skill, pub, lo, hi in rows:
            c.num(f"F.{role[:6]}.{skill}", F, f"{role}: {skill}", pub, share(s[skill][b]))
            c.interval(
                f"F.{role[:6]}.{skill}.ci",
                F,
                "Khoảng",
                lo,
                hi,
                boot_share_ci(a["cid"], s[skill], b),
                "pct",
            )
    f = a[da]
    c.num("F.da.n", F, "Tin Data Analyst", "354", len(f))
    c.num(
        "F.da.field",
        F,
        "DA không yêu cầu hoặc dưới 1 năm (%)",
        "26,3",
        share(f["band"] == BANDS[0]),
    )
    c.interval(
        "F.da.field.ci",
        F,
        "Khoảng",
        "21,1",
        "31,4",
        boot_share_ci(a["cid"], a["band"] == BANDS[0], da),
        "pct",
    )
    c.num("F.da.entry", F, "DA nhận người mới (%)", "28,8", share(f["is_entry_level"]))
    rest = f[f["grp"] != "C"]
    c.num("F.da.boC", F, "Bỏ nhóm C: DA nhận người mới (%)", "8,1", share(rest["is_entry_level"]))
    c.nums("F.da.boC.kn", F, "6/74", ["6", "74"], [rest["is_entry_level"].sum(), len(rest)])
    pay = f[f["pay_ok"]]
    c.num("F.pay.med", F, "Trung vị DA", "17,3", pay["pay"].median())
    c.interval(
        "F.pay.ci",
        F,
        "Khoảng",
        "15,5",
        "19,0",
        pct_ci(boot_quantile(pay["cid"], pay["pay"], reps=10000)),
        "money",
    )
    c.num("F.pay.n", F, "n", "184", len(pay))
    new = pay[pay["is_entry_level"]]
    c.num("F.new.med", F, "Trung vị DA người mới", "12,4", new["pay"].median())
    c.interval(
        "F.new.ci",
        F,
        "Khoảng",
        "11,5",
        "15,7",
        pct_ci(boot_quantile(new["cid"], new["pay"], reps=10000)),
        "money",
    )
    c.num("F.new.n", F, "n", "48", len(new))
    c.nums("F.new.q", F, "Nửa giữa người mới", ["9,7", "25,0"], new["pay"].quantile([0.25, 0.75]))
    c.num("F.pay.share", F, "DA ghi lương so được (%)", "52,0", share(f["pay_ok"]))
    c.interval(
        "F.pay.share.ci",
        F,
        "Khoảng",
        "45,2",
        "58,4",
        boot_share_ci(a["cid"], a["pay_ok"], da),
        "pct",
    )
    rest_pay = rest[rest["pay_ok"]]
    c.num("F.pay.boC", F, "Bỏ C: trung vị", "15,0", rest_pay["pay"].median())
    c.num("F.pay.boC.n", F, "n", "66", len(rest_pay))
    a22 = D.p[D.p["grp"] == "A"]
    for key, frame, y22, y25 in (("gop", D.p, "6,3", "23,6"), ("A", a22, "6,3", "10,9")):
        c.nums(
            f"F.trend.{key}",
            F,
            f"Trên 10.000, {key}: 2022, 2025",
            [y22, y25],
            [1e4 * frame.loc[frame["year"] == y, "data_ai"].mean() for y in (2022, 2025)],
        )
    c.nums(
        "F.trend.k",
        F,
        "Tin Data/AI trong A 2022, 2025",
        ["53", "155"],
        [a22.loc[a22["year"] == y, "data_ai"].sum() for y in (2022, 2025)],
    )
    pv = D.prov[D.prov["id"].isin(a["id"])]
    for name, pub, lo, hi in (
        ("Hà Nội", "56,2", "50,6", "62,0"),
        ("TP. Hồ Chí Minh", "38,4", "33,2", "44,1"),
    ):
        w = a["id"].map(pv[pv["province"] == name].groupby("id")["weight"].sum()).fillna(0)
        c.num(f"F.place.{name[:2]}", F, name, pub, 100 * w.mean())
        _ = (lo, hi)
