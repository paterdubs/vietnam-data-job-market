"""reports/results/notes_data_jobs.md: current Data/AI postings, 2025-2026, every source."""

from __future__ import annotations

from itertools import combinations

import checks as c
import numpy as np
import pandas as pd
from common import (
    ALL,
    BANDS,
    D,
    boot_diff_ci,
    boot_quantile,
    boot_share_ci,
    boot_sums,
    pct_ci,
    share,
    wilson,
)

DOC = "reports/results/notes_data_jobs.md"
CITY = ("Hà Nội", "TP. Hồ Chí Minh")


def props(code, desc, hit, base, cid, pub_share, wil=None, comp=None, pub_count=None):
    """Count, share, Wilson and company interval of one proportion."""
    k, n = int(hit[base].sum()), int(base.sum())
    if pub_count is not None:
        c.num(f"{code}.k", DOC, f"Số tin: {desc}", pub_count, k)
    c.num(code, DOC, f"Tỷ lệ: {desc}", pub_share, 100 * k / n)
    if wil:
        got = wilson(k, n)
        c.nums(f"{code}.w", DOC, f"Wilson: {desc}", list(wil), list(got))
    if comp:
        c.interval(
            f"{code}.co",
            DOC,
            f"Khoảng theo công ty: {desc}",
            *comp,
            boot_share_ci(cid, hit, base),
            "pct",
        )


def structure() -> None:
    a = D.ai
    every = np.ones(len(a), bool)
    for code, pub in (("n", "1.013"), ("req", "847"), ("pay", "503")):
        got = {"n": len(a), "req": int(a["has_req"].sum()), "pay": int(a["pay_ok"].sum())}[code]
        c.num(f"C.{code}", DOC, f"Data/AI hiện trạng: {code}", pub, got)
    small = (
        ~a["role"].isin(["Data Analyst", "AI/ML Engineer", "Data Engineer", "Data Scientist"])
    ).to_numpy()
    for key, hit, n, s, wl, co in (
        ("DA", a["role"] == "Data Analyst", "354", "34,9", ("32,1", "37,9"), ("31,6", "38,6")),
        ("AI", a["role"] == "AI/ML Engineer", "353", "34,8", ("32,0", "37,8"), ("31,1", "38,8")),
        ("DE", a["role"] == "Data Engineer", "163", "16,1", ("14,0", "18,5"), ("13,8", "18,4")),
        ("DS", a["role"] == "Data Scientist", "99", "9,8", ("8,1", "11,8"), ("6,6", "13,2")),
        ("nho", small, "44", "4,3", ("3,3", "5,8"), ("3,0", "5,7")),
    ):
        props(f"C1.role.{key}", f"vị trí {key}", np.asarray(hit), every, a["cid"], s, wl, co, n)
    for key, g, s0, s1 in (("boA", "A", "35,6", "33,3"), ("boC", "C", "31,0", "44,0")):
        f = a[a["grp"] != g]
        c.nums(
            f"C1.{key}",
            DOC,
            f"Bỏ {g}: AI/ML, Data Analyst (%)",
            [s0, s1],
            [share(f["role"] == "AI/ML Engineer"), share(f["role"] == "Data Analyst")],
        )
    c.num("C1.boC.n", DOC, "Bỏ C: n", "168", int((a["grp"] != "C").sum()))
    top = a["cid"].value_counts()
    c.num("C1.posters", DOC, "Số đơn vị đăng", "614", a["cid"].nunique())
    c.num("C1.top10", DOC, "10 đơn vị lớn nhất (%)", "16,5", 100 * top.head(10).sum() / len(a))
    c.num(
        "C1.once",
        DOC,
        "Mỗi công ty–tiêu đề một lần",
        "947",
        len(a.drop_duplicates(["cid", "title"])),
    )
    c.unclear(
        "C1.level",
        DOC,
        "Bảng cấp bậc (841 / 87 / 45 / 40)",
        "83,0%; 8,6%; 4,4%; 3,9%",
        "thiết kế không định nghĩa cách gom ô cấp bậc gốc",
    )
    for key, hit, n, s in (
        ("3-4", a["band"] == BANDS[3], "297", "29,3"),
        ("0", a["band"] == BANDS[0], "272", "26,9"),
        ("2", a["band"] == BANDS[2], "180", "17,8"),
        ("1", a["band"] == BANDS[1], "152", "15,0"),
        ("5", a["band"] == BANDS[4], "94", "9,3"),
        ("khac", a["band"] == "không rõ", "18", "1,8"),
    ):
        props(
            f"C1.exp.{key}", f"kinh nghiệm {key}", hit.to_numpy(), every, a["cid"], s, pub_count=n
        )
    c.unclear(
        "C1.industry",
        DOC,
        "Bảng nhóm ngành và ngành theo vị trí",
        "63,4% CNTT, …",
        "nhóm ngành không được định nghĩa trong thiết kế",
    )
    places()


def places() -> None:
    a = D.ai
    pv = D.prov[D.prov["id"].isin(a["id"])]
    w = {
        n: a["id"].map(pv[pv["province"] == n].groupby("id")["weight"].sum()).fillna(0).to_numpy()
        for n in CITY
    }
    rows = (
        ("all", np.ones(len(a), bool), "1.013", "56,2", ("50,6", "62,0"), "38,4", ("33,2", "44,1")),
        (
            "boA",
            (a["grp"] != "A").to_numpy(),
            "855",
            "60,5",
            ("54,4", "66,6"),
            "35,6",
            ("29,8", "41,8"),
        ),
        (
            "boB",
            (a["grp"] != "B").to_numpy(),
            "1.003",
            "56,2",
            ("50,5", "62,0"),
            "38,4",
            ("33,2", "44,0"),
        ),
        (
            "boC",
            (a["grp"] != "C").to_numpy(),
            "168",
            "34,8",
            ("20,0", "48,6"),
            "52,4",
            ("40,7", "65,9"),
        ),
        (
            "2025",
            (a["year"] == 2025).to_numpy(),
            "343",
            "52,0",
            ("45,4", "58,7"),
            "39,9",
            ("33,9", "46,9"),
        ),
        (
            "2026",
            (a["year"] == 2026).to_numpy(),
            "670",
            "58,4",
            ("50,8", "65,6"),
            "37,6",
            ("30,7", "45,4"),
        ),
    )
    for key, base, n, hn, hnci, hcm, hcmci in rows:
        c.num(f"C1.place.{key}.n", DOC, f"Địa điểm {key}: n", n, int(base.sum()))
        for name, pub, ci in ((CITY[0], hn, hnci), (CITY[1], hcm, hcmci)):
            code = f"C1.place.{key}.{name[:2]}"
            c.num(code, DOC, f"{name}, {key}", pub, share(w[name][base]))
            f = a[base]
            s = boot_sums(f["cid"], np.c_[w[name][base], np.ones(len(f))])
            c.interval(
                f"{code}.ci",
                DOC,
                f"Khoảng {name}, {key}",
                *ci,
                pct_ci(100 * s[:, 0] / s[:, 1]),
                "pct",
            )
    for name, lo, hi in ((CITY[0], "53,2", "59,3"), (CITY[1], "35,4", "41,4")):
        c.nums(
            f"C1.place.w.{name[:2]}",
            DOC,
            f"Wilson {name}",
            [lo, hi],
            list(wilson(w[name].sum(), len(a))),
            "Wilson áp trên tổng trọng số, không phải số đếm nguyên",
        )
    c.skipped(
        "C1.citytag",
        DOC,
        "Thẻ thành phố: 13 tin, 8 đổi tỉnh, Hà Nội còn 55,8%",
        "13; 8; 55,8%",
        "cần chạy lại bộ đọc tỉnh trên địa chỉ đã sửa",
    )


def base_of(role: str) -> np.ndarray:
    a = D.ai
    base = a["has_req"].to_numpy()
    return base if role == ALL else base & (a["role"] == role).to_numpy()


def skills() -> None:
    a, s = D.ai, D.skills
    tables = {
        ALL: (
            "847",
            [
                ("Python", "571", "67,4", "64,2", "70,5", "64,1", "70,9"),
                ("SQL", "441", "52,1", "48,7", "55,4", "47,4", "56,6"),
                ("Machine Learning", "368", "43,4", "40,1", "46,8", "38,9", "47,9"),
                ("Power BI", "250", "29,5", "26,5", "32,7", "25,5", "33,0"),
                ("Deep Learning", "200", "23,6", "20,9", "26,6", "20,2", "26,9"),
                ("PyTorch", "190", "22,4", "19,8", "25,4", "18,6", "26,7"),
            ],
        ),
        "Data Analyst": (
            "294",
            [
                ("SQL", "194", "66,0", "60,4", "71,2", "59,9", "71,9"),
                ("Power BI", "173", "58,8", "53,1", "64,3", "52,5", "65,6"),
                ("Excel", "160", "54,4", "48,7", "60,0", "48,3", "60,4"),
                ("Python", "129", "43,9", "38,3", "49,6", "37,9", "50,4"),
                ("Tableau", "117", "39,8", "34,4", "45,5", "33,3", "46,3"),
                ("Statistics", "61", "20,7", "16,5", "25,7", "16,3", "25,6"),
                ("Data Warehouse", "60", "20,4", "16,2", "25,4", "15,0", "25,6"),
            ],
        ),
        "AI/ML Engineer": (
            "296",
            [
                ("Python", "251", "84,8", "80,3", "88,4", "79,7", "89,7"),
                ("Machine Learning", "209", "70,6", "65,2", "75,5", "63,1", "78,2"),
                ("PyTorch", "169", "57,1", "51,4", "62,6", "49,8", "64,3"),
                ("TensorFlow", "163", "55,1", "49,4", "60,6", "47,4", "62,0"),
                ("Deep Learning", "161", "54,4", "48,7", "60,0", "47,1", "61,7"),
                ("LLM", "138", "46,6", "41,0", "52,3", "38,6", "54,4"),
                ("NLP", "126", "42,6", "37,1", "48,3", "34,0", "50,7"),
            ],
        ),
        "Data Engineer": (
            "130",
            [
                ("SQL", "113", "86,9", "80,1", "91,7", "80,0", "92,9"),
                ("Python", "104", "80,0", "72,3", "86,0", "71,9", "87,2"),
                ("ETL", "90", "69,2", "60,8", "76,5", "60,3", "78,3"),
                ("Data Warehouse", "78", "60,0", "51,4", "68,0", "50,0", "69,8"),
                ("Spark", "74", "56,9", "48,3", "65,1", "47,1", "66,1"),
                ("AWS", "58", "44,6", "36,3", "53,2", "35,3", "54,0"),
                ("Data Modeling", "54", "41,5", "33,4", "50,1", "32,6", "51,3"),
            ],
        ),
        "Data Scientist": (
            "86",
            [
                ("Machine Learning", "82", "95,3", "88,6", "98,2", "87,9", "100,0"),
                ("Python", "76", "88,4", "79,9", "93,6", "80,6", "97,0"),
                ("SQL", "61", "70,9", "60,6", "79,5", "56,7", "83,6"),
                ("Statistics", "54", "62,8", "52,2", "72,3", "48,3", "74,8"),
                ("R", "38", "44,2", "34,2", "54,7", "24,6", "60,0"),
            ],
        ),
    }
    generic = set(D.skill_info.loc[D.skill_info["is_generic"], "skill"])
    for role, (n, rows) in tables.items():
        base = base_of(role)
        c.num(f"C2.{role}.n", DOC, f"n có yêu cầu, {role}", n, int(base.sum()))
        ranked = (
            s[base].sum().drop(labels=list(generic)).sort_values(ascending=False, kind="stable")
        )
        published = [r[0] for r in rows]
        c.text(
            f"C2.{role}.top",
            DOC,
            f"Thứ tự kỹ năng đầu bảng, {role}",
            ", ".join(published),
            ", ".join(ranked.index[: len(published)]),
        )
        for skill, k, sh, wl, wh, cl, ch in rows:
            props(
                f"C2.{role}.{skill}",
                f"{skill}, {role}",
                s[skill].to_numpy(),
                base,
                a["cid"],
                sh,
                (wl, wh),
                (cl, ch),
                k,
            )
    for role, ai, aici, nosql, nq in (
        (ALL, "49,1", ("44,8", "53,2"), "8,3", ("5,7", "11,2")),
        ("Data Analyst", "13,9", ("9,5", "18,4"), "2,0", ("0,4", "3,9")),
        ("AI/ML Engineer", "95,3", ("92,6", "97,7"), "7,4", ("4,1", "11,1")),
        ("Data Engineer", "28,5", ("19,4", "38,4"), "24,6", ("17,2", "33,1")),
        ("Data Scientist", "60,5", ("46,7", "74,5"), "9,3", ("0,0", "25,0")),
    ):
        for skill, pub, ci in (("AI", ai, aici), ("NoSQL", nosql, nq)):
            props(
                f"C2.gen.{role}.{skill}",
                f"{skill}, {role}",
                s[skill].to_numpy(),
                base_of(role),
                a["cid"],
                pub,
                comp=ci,
            )
    base = base_of(ALL) & (a["grp"] != "C").to_numpy()
    c.num("C2.boC.n", DOC, "Bỏ C: n có yêu cầu", "167", int(base.sum()))
    c.num("C2.boC.excel", DOC, "Bỏ C: Excel (%)", "29,9", share(s["Excel"][base]))
    wider = total = 0
    for role in tables:
        base = base_of(role)
        ranked = (
            s[base].sum().drop(labels=list(generic)).sort_values(ascending=False, kind="stable")
        )
        for skill in ranked.index[:10]:
            lo, hi = wilson(s[skill][base].sum(), base.sum())
            clo, chi = boot_share_ci(a["cid"], s[skill], base)
            wider += chi - clo > hi - lo
            total += 1
    ok = abs(wider - 47) <= 2 and total == 50
    c.add(
        "C2.wider",
        DOC,
        "Khoảng theo công ty rộng hơn Wilson (trên 50 dòng)",
        "47",
        f"{wider}/{total}",
        "±2",
        c.MATCH if ok else c.DIFF,
        "phụ thuộc bootstrap",
    )
    contrasts()


def contrasts() -> None:
    a, s = D.ai, D.skills
    rows = (
        ("AI/ML Engineer", "Power BI", "56,8", "50,2", "63,5"),
        ("AI/ML Engineer", "Excel", "52,4", "46,1", "58,7"),
        ("AI/ML Engineer", "SQL", "52,1", "44,5", "59,8"),
        ("AI/ML Engineer", "Tableau", "38,1", "31,5", "45,1"),
        ("AI/ML Engineer", "Machine Learning", "−56,3", "−65,0", "−47,8"),
        ("AI/ML Engineer", "PyTorch", "−55,7", "−63,2", "−48,1"),
        ("AI/ML Engineer", "TensorFlow", "−53,7", "−60,9", "−45,9"),
        ("AI/ML Engineer", "Python", "−40,9", "−49,2", "−32,6"),
        ("Data Engineer", "Excel", "51,3", "43,9", "57,8"),
        ("Data Engineer", "Power BI", "34,2", "24,0", "44,2"),
        ("Data Engineer", "Tableau", "29,8", "21,0", "37,8"),
        ("Data Engineer", "ETL", "−58,3", "−67,2", "−49,1"),
        ("Data Engineer", "Spark", "−53,9", "−63,1", "−44,0"),
        ("Data Engineer", "Data Warehouse", "−39,6", "−50,7", "−28,5"),
        ("Data Engineer", "AWS", "−39,2", "−48,8", "−29,8"),
        ("Data Engineer", "Python", "−36,1", "−44,8", "−25,8"),
        ("Data Engineer", "SQL", "−20,9", "−29,6", "−11,7"),
    )
    da = base_of("Data Analyst")
    for other, skill, diff, lo, hi in rows:
        b = base_of(other)
        code = f"C2.diff.{other[:6]}.{skill}"
        c.num(
            code,
            DOC,
            f"Data Analyst − {other}: {skill}",
            diff,
            share(s[skill][da]) - share(s[skill][b]),
        )
        c.interval(
            f"{code}.ci",
            DOC,
            f"Khoảng {skill} vs {other}",
            lo,
            hi,
            boot_diff_ci(a["cid"], s[skill], da, s[skill], b),
            "pct",
        )


def pair_stats(skill_a, skill_b, base, by_role: bool):
    """(shared, lift, ci) and, when by_role, the lift against the within-role expectation."""
    a, s = D.ai, D.skills
    x, y = s[skill_a].to_numpy(float)[base], s[skill_b].to_numpy(float)[base]
    roles = sorted(a["role"].unique())
    r = a["role"].to_numpy()[base]
    cols = [np.ones(len(x)), x, y, x * y]
    for role in roles:
        m = (r == role).astype(float)
        cols += [m, m * x, m * y]
    values = np.column_stack(cols)
    point = values.sum(0, keepdims=True)
    boot = boot_sums(a["cid"][base], values)

    def lifts(t):
        plain = t[:, 3] * t[:, 0] / (t[:, 1] * t[:, 2])
        expected = sum(
            t[:, 5 + 3 * i] * t[:, 6 + 3 * i] / np.maximum(t[:, 4 + 3 * i], 1)
            for i in range(len(roles))
        )
        return plain, t[:, 3] / expected

    with np.errstate(divide="ignore", invalid="ignore"):
        (lift, within), (bl, bw) = lifts(point), lifts(boot)
    return int(point[0, 3]), float(lift[0]), pct_ci(bl), float(within[0]), pct_ci(bw)


def pairs() -> None:
    base = base_of(ALL)
    for x, y, k, lift, lo, hi, within, wlo, whi in (
        ("NumPy", "Pandas", "61", "11,11", "8,87", "14,72", "8,18", "4,90", "12,21"),
        ("AWS", "Azure", "116", "4,31", "3,74", "5,02", "2,78", "2,37", "3,24"),
        ("PyTorch", "TensorFlow", "180", "4,27", "3,62", "5,14", "1,86", "1,63", "2,14"),
        ("Power BI", "Tableau", "157", "3,15", "2,80", "3,59", "1,84", "1,64", "2,04"),
        ("Hadoop", "Spark", "74", "6,20", "5,17", "7,87", "2,06", "1,71", "2,47"),
        ("Power BI", "SQL", "206", "1,58", "1,46", "1,74", "1,20", "1,13", "1,28"),
        ("Python", "SQL", "326", "1,10", "1,05", "1,15", "1,20", "1,15", "1,25"),
        ("Excel", "Power BI", "118", "2,18", "1,94", "2,48", "1,15", "1,06", "1,26"),
        ("LLM", "PyTorch", "79", "2,32", "1,91", "2,72", "0,98", "0,83", "1,10"),
        ("Deep Learning", "LLM", "78", "2,17", "1,79", "2,58", "1,00", "0,86", "1,14"),
        ("Excel", "Tableau", "75", "2,05", "1,74", "2,43", "1,08", "0,95", "1,23"),
        ("Excel", "SQL", "123", "1,29", "1,15", "1,44", "1,03", "0,94", "1,11"),
    ):
        got_k, got, ci, got_w, wci = pair_stats(x, y, base, True)
        code = f"C3.{x}+{y}"
        c.num(f"{code}.k", DOC, f"Tin chung {x}+{y}", k, got_k)
        c.num(code, DOC, f"Lift {x}+{y}", lift, got)
        c.interval(f"{code}.ci", DOC, f"Khoảng lift {x}+{y}", lo, hi, ci, "lift")
        c.num(f"{code}.vt", DOC, f"Lift theo vị trí {x}+{y}", within, got_w)
        c.interval(f"{code}.vtci", DOC, f"Khoảng lift theo vị trí {x}+{y}", wlo, whi, wci, "lift")
    for role, x, y, k, n, lift, lo, hi in (
        ("Data Analyst", "Power BI", "Tableau", "114", "294", "1,66", "1,49", "1,85"),
        ("Data Analyst", "Python", "SQL", "118", "294", "1,39", "1,27", "1,53"),
        ("Data Analyst", "Power BI", "SQL", "138", "294", "1,21", "1,13", "1,31"),
        ("Data Analyst", "Excel", "Power BI", "108", "294", "1,15", "1,05", "1,26"),
        ("AI/ML Engineer", "PyTorch", "TensorFlow", "159", "296", "1,71", "1,53", "1,95"),
        ("AI/ML Engineer", "Deep Learning", "PyTorch", "127", "296", "1,38", "1,26", "1,53"),
        ("AI/ML Engineer", "AWS", "Azure", "46", "296", "5,05", "3,86", "6,86"),
        ("Data Engineer", "Hadoop", "Spark", "46", "130", "1,65", "1,42", "1,97"),
        ("Data Engineer", "Data Warehouse", "ETL", "69", "130", "1,28", "1,16", "1,45"),
    ):
        base = base_of(role)
        got_k, got, ci, _, _ = pair_stats(x, y, base, False)
        code = f"C3.{role[:6]}.{x}+{y}"
        c.num(f"{code}.k", DOC, f"Tin chung {x}+{y}, {role}", k, got_k)
        c.num(f"{code}.n", DOC, f"n, {role}", n, int(base.sum()))
        c.num(code, DOC, f"Lift {x}+{y}, {role}", lift, got)
        c.interval(f"{code}.ci", DOC, "Khoảng lift", lo, hi, ci, "lift")
    all_pairs()


def all_pairs() -> None:
    base = base_of(ALL)
    generic = set(D.skill_info.loc[D.skill_info["is_generic"], "skill"])
    m = D.skills[base].drop(columns=list(generic))
    co = m.T.astype(int) @ m.astype(int)
    keep = [(x, y) for x, y in combinations(m.columns, 2) if co.at[x, y] >= 30]
    c.num("C3.pairs", DOC, "Số cặp đủ 30 tin chung", "381", len(keep))
    counts = {"cả": 0, "nghề": 0, "chưa": 0, "ít": 0}
    for x, y in keep:
        _, _, (lo, hi), _, (wlo, _) = pair_stats(x, y, base, True)
        if hi < 1:
            counts["ít"] += 1
        elif lo <= 1:
            counts["chưa"] += 1
        else:
            counts["cả" if wlo > 1 else "nghề"] += 1
    for key, pub in (("cả", 229), ("nghề", 98), ("chưa", 38), ("ít", 16)):
        tol = max(5, round(0.1 * pub))
        ok = abs(counts[key] - pub) <= tol
        c.add(
            f"C3.kind.{key}",
            DOC,
            f"Số cặp loại '{key}'",
            str(pub),
            str(counts[key]),
            f"±{tol}",
            c.MATCH if ok else c.DIFF,
            "quy tắc phân loại suy ra từ chữ: khoảng lift và khoảng lift theo vị trí so với 1",
        )


def cell(f: pd.DataFrame, code, desc, n, q1, med, q3, lo, hi) -> None:
    f = f[f["pay_ok"]]
    c.num(f"{code}.n", DOC, f"n lương: {desc}", n, len(f))
    c.nums(
        f"{code}.q", DOC, f"Tứ phân vị: {desc}", [q1, med, q3], f["pay"].quantile([0.25, 0.5, 0.75])
    )
    c.interval(
        f"{code}.ci",
        DOC,
        f"Khoảng trung vị: {desc}",
        lo,
        hi,
        pct_ci(boot_quantile(f["cid"], f["pay"])),
        "money",
    )


def salary() -> None:
    a = D.ai
    da, ai, de = (a["role"] == r for r in ("Data Analyst", "AI/ML Engineer", "Data Engineer"))
    cell(a, "C4.all", "mọi tin", "503", "13,4", "21,2", "34,6", "19,4", "24,5")
    cell(a[da], "C4.DA", "Data Analyst", "184", "12,2", "17,3", "24,5", "15,5", "19,0")
    cell(a[ai], "C4.AI", "AI/ML", "195", "15,0", "24,5", "38,7", "21,2", "30,0")
    cell(a[de], "C4.DE", "Data Engineer", "74", "17,3", "24,5", "36,9", "22,4", "26,5")
    for code, x, lo, hi in (("AI", ai, "3,9", "12,7"), ("DE", de, "4,6", "9,5")):
        f = a[(x | da) & a["pay_ok"]]
        first = x[f.index].to_numpy()
        diff = f.loc[first, "pay"].median() - f.loc[~first, "pay"].median()
        c.num(f"C4.gap.{code}", DOC, f"Chênh {code} − DA (triệu)", "7,2", diff)
        boot = boot_quantile(f["cid"], f["pay"], keep=first) - boot_quantile(
            f["cid"], f["pay"], keep=~first
        )
        c.interval(f"C4.gap.{code}.ci", DOC, "Khoảng chênh", lo, hi, pct_ci(boot), "money")
    for role, band, *vals in (
        (ai, 0, "47", "10,1", "17,3", "32,5", "12,2", "30,0"),
        (ai, 2, "42", "24,5", "34,6", "39,7", "24,5", "38,7"),
        (ai, 3, "58", "17,3", "24,5", "44,1", "21,2", "38,7"),
        (da, 0, "40", "11,3", "13,0", "25,6", "12,2", "21,5"),
        (da, 1, "35", "11,5", "13,4", "18,1", "12,2", "17,3"),
        (da, 2, "32", "12,7", "17,7", "22,9", "14,7", "21,2"),
        (da, 3, "58", "13,6", "18,8", "24,5", "16,2", "21,2"),
        (de, 3, "32", "21,2", "24,5", "38,7", "21,2", "38,7"),
    ):
        name = a.loc[role, "role"].iloc[0]
        cell(
            a[role & (a["band"] == BANDS[band])],
            f"C4.{name[:6]}.{band}",
            f"{name}, {BANDS[band]}",
            *vals,
        )
    pay = a[a["pay_ok"]]
    size = pay.groupby(["role", "band"]).size()
    c.num("C4.cells", DOC, "Số ô vị trí × kinh nghiệm đủ 30 tin", "8", int((size >= 30).sum()))
    disclosure()


def disclosure() -> None:
    a = D.ai
    every = np.ones(len(a), bool)
    for key, base, n, k, s, ci in (
        ("all", every, "1.013", "503", "49,7", ("44,2", "55,2")),
        ("DA", a["role"] == "Data Analyst", "354", "184", "52,0", ("45,2", "58,4")),
        ("AI", a["role"] == "AI/ML Engineer", "353", "195", "55,2", ("48,4", "62,2")),
        ("DE", a["role"] == "Data Engineer", "163", "74", "45,4", ("36,1", "56,0")),
        ("DS", a["role"] == "Data Scientist", "99", "29", "29,3", ("17,2", "44,1")),
        ("A", a["grp"] == "A", "158", "145", "91,8", ("86,7", "96,2")),
        ("C", a["grp"] == "C", "845", "348", "41,2", ("35,7", "46,9")),
    ):
        base = np.asarray(base)
        c.num(f"C4.disc.{key}.n", DOC, f"Tin {key}", n, int(base.sum()))
        props(
            f"C4.disc.{key}",
            f"có lương {key}",
            a["pay_ok"].to_numpy(),
            base,
            a["cid"],
            s,
            comp=ci,
            pub_count=k,
        )
    for g, med, n in (("C", "24,5", "348"), ("A", "17,3", "145")):
        f = a[(a["grp"] == g) & a["pay_ok"]]
        c.num(f"C4.grp.{g}", DOC, f"Trung vị nhóm {g}", med, f["pay"].median())
        c.num(f"C4.grp.{g}.n", DOC, f"n nhóm {g}", n, len(f))
    da = a[a["role"] == "Data Analyst"]
    for g, pub, n in (("A", "88,4", "69"), ("C", "42,1", "280")):
        f = da[da["grp"] == g]
        c.num(f"C4.da.{g}", DOC, f"DA nhóm {g}: có lương (%)", pub, share(f["pay_ok"]))
        c.num(f"C4.da.{g}.n", DOC, f"DA nhóm {g}: n", n, len(f))
    f = da[(da["grp"] != "C") & da["pay_ok"]]
    c.num("C4.da.boC", DOC, "Bỏ C: trung vị DA", "15,0", f["pay"].median())
    c.num("C4.da.boC.n", DOC, "Bỏ C: n", "66", len(f))


def entry() -> None:
    a = D.ai
    e = a[a["is_entry_level"]]
    text = a["entry_from_text"].fillna(False).astype(bool)
    signals = {
        "field": a["entry_from_experience"],
        "title": a["entry_from_title"],
        "type": a["entry_from_job_type"],
        "text": text,
    }
    count = sum(v.astype(int) for v in signals.values())
    for key, n, s, only in (
        ("field", "271", "91,2", "181"),
        ("title", "109", "36,7", "7"),
        ("type", "33", "11,1", "1"),
        ("text", "10", "3,4", "5"),
    ):
        hit = signals[key]
        c.num(f"C6.sig.{key}", DOC, f"Dấu hiệu {key}: số tin", n, int(hit[e.index].sum()))
        c.num(f"C6.sig.{key}.s", DOC, f"Dấu hiệu {key}: tỷ lệ", s, share(hit[e.index]))
        c.num(
            f"C6.sig.{key}.only",
            DOC,
            f"Chỉ dấu hiệu {key}",
            only,
            int((hit & (count == 1) & a["is_entry_level"]).sum()),
        )
    every = np.ones(len(a), bool)
    for key, base, n, k, s, ci in (
        ("all", every, "1.013", "297", "29,3", ("25,8", "32,9")),
        ("DA", a["role"] == "Data Analyst", "354", "102", "28,8", ("23,9", "34,2")),
        ("AI", a["role"] == "AI/ML Engineer", "353", "117", "33,1", ("27,6", "39,2")),
        ("DE", a["role"] == "Data Engineer", "163", "44", "27,0", ("19,8", "34,2")),
        ("DS", a["role"] == "Data Scientist", "99", "28", "28,3", ("18,3", "41,3")),
    ):
        base = np.asarray(base)
        c.num(f"C6.{key}.n", DOC, f"n {key}", n, int(base.sum()))
        props(
            f"C6.{key}",
            f"nhận người mới {key}",
            a["is_entry_level"].to_numpy(),
            base,
            a["cid"],
            s,
            comp=ci,
            pub_count=k,
        )
    for key, base, pub, n in (
        ("2025", a["year"] == 2025, "14,9", "343"),
        ("2026", a["year"] == 2026, "36,7", "670"),
        ("boC", a["grp"] != "C", "12,5", "168"),
        ("DA2025", (a["year"] == 2025) & (a["role"] == "Data Analyst"), "12,1", "116"),
        ("DA2026", (a["year"] == 2026) & (a["role"] == "Data Analyst"), "37,0", "238"),
    ):
        c.num(
            f"C6.by.{key}", DOC, f"Tỷ lệ người mới {key}", pub, share(a.loc[base, "is_entry_level"])
        )
        c.num(f"C6.by.{key}.n", DOC, f"n {key}", n, int(base.sum()))
    for y, pub, n in ((2025, "64,7", "51"), (2026, "30,9", "246")):
        f = e[e["year"] == y]
        c.num(
            f"C6.title.{y}",
            DOC,
            f"Tiêu đề trong tin người mới {y} (%)",
            pub,
            share(f["entry_from_title"]),
        )
        c.num(f"C6.title.{y}.n", DOC, f"Tin người mới {y}", n, len(f))
    c.num(
        "C6.field.2025",
        DOC,
        "Ô kinh nghiệm trong tin người mới 2025 (%)",
        "62,7",
        share(e.loc[e["year"] == 2025, "entry_from_experience"]),
    )
    entry_skills()
    entry_salary()


def entry_skills() -> None:
    a, s = D.ai, D.skills
    tables = {
        ALL: (
            "154",
            "847",
            [
                ("Python", "66,2", "67,4", "−1,2", "−8,9", "6,7"),
                ("Machine Learning", "46,1", "43,4", "2,7", "−5,0", "10,2"),
                ("SQL", "39,6", "52,1", "−12,5", "−20,3", "−5,1"),
                ("Power BI", "27,3", "29,5", "−2,2", "−8,2", "3,8"),
                ("Deep Learning", "26,0", "23,6", "2,4", "−4,3", "8,6"),
                ("Excel", "23,4", "21,6", "1,8", "−4,7", "8,3"),
                ("Data Warehouse", "6,5", "18,7", "−12,2", "−16,1", "−7,9"),
                ("ETL", "5,8", "16,4", "−10,6", "−14,8", "−6,4"),
                ("Data Modeling", "3,9", "12,9", "−9,0", "−12,9", "−4,9"),
                ("Google Sheets", "9,1", "4,0", "5,1", "1,1", "9,4"),
            ],
        ),
        "Data Analyst": (
            "50",
            "294",
            [
                ("Excel", "64,0", "54,4", "9,6", "−3,2", "22,2"),
                ("SQL", "58,0", "66,0", "−8,0", "−21,3", "4,3"),
                ("Power BI", "54,0", "58,8", "−4,8", "−18,4", "9,5"),
                ("Tableau", "34,0", "39,8", "−5,8", "−19,2", "8,2"),
                ("Python", "32,0", "43,9", "−11,9", "−25,0", "2,9"),
                ("Data Warehouse", "8,0", "20,4", "−12,4", "−20,0", "−4,2"),
                ("ETL", "2,0", "10,9", "−8,9", "−14,1", "−3,7"),
                ("Data Modeling", "4,0", "12,6", "−8,6", "−14,6", "−2,7"),
            ],
        ),
        "AI/ML Engineer": (
            "70",
            "296",
            [
                ("Python", "85,7", "84,8", "0,9", "−7,6", "8,5"),
                ("Machine Learning", "71,4", "70,6", "0,8", "−10,2", "11,4"),
                ("Deep Learning", "51,4", "54,4", "−3,0", "−14,6", "7,0"),
                ("TensorFlow", "47,1", "55,1", "−7,9", "−19,1", "2,5"),
                ("PyTorch", "41,4", "57,1", "−15,7", "−27,2", "−6,0"),
                ("LLM", "32,9", "46,6", "−13,8", "−24,1", "−3,2"),
                ("Fine-tuning", "8,6", "23,6", "−15,1", "−23,3", "−7,2"),
                ("RAG", "12,9", "24,7", "−11,8", "−18,9", "−3,9"),
                ("Docker", "24,3", "36,8", "−12,5", "−23,7", "−1,5"),
            ],
        ),
    }
    entry = a["is_entry_level"].to_numpy()
    for role, (ne, n, rows) in tables.items():
        every = base_of(role)
        new = every & entry
        c.num(f"C6.sk.{role}.ne", DOC, f"Tin người mới có yêu cầu, {role}", ne, int(new.sum()))
        c.num(f"C6.sk.{role}.n", DOC, f"Mọi tin, {role}", n, int(every.sum()))
        for skill, pe, pa, diff, lo, hi in rows:
            code = f"C6.sk.{role}.{skill}"
            ve, va = share(s[skill][new]), share(s[skill][every])
            c.nums(
                code,
                DOC,
                f"{skill}, {role}: người mới, mọi tin, chênh",
                [pe, pa, diff],
                [ve, va, ve - va],
            )
            c.interval(
                f"{code}.ci",
                DOC,
                f"Khoảng {skill}, {role}",
                lo,
                hi,
                boot_diff_ci(a["cid"], s[skill], new, s[skill], every),
                "pct",
            )


def entry_salary() -> None:
    a = D.ai
    e = a[a["is_entry_level"]]
    cell(e, "C6.pay.all", "mọi tin người mới", "138", "8,4", "13,0", "30,0", "12,2", "22,4")
    cell(
        e[e["role"] == "Data Analyst"],
        "C6.pay.DA",
        "DA người mới",
        "48",
        "9,7",
        "12,4",
        "25,0",
        "11,5",
        "15,7",
    )
    cell(
        e[e["role"] == "AI/ML Engineer"],
        "C6.pay.AI",
        "AI/ML người mới",
        "56",
        "6,4",
        "12,9",
        "30,0",
        "10,0",
        "22,4",
    )
    f = e[(e["year"] == 2026) & e["pay_ok"]]
    c.num("C6.pay.2026", DOC, "Người mới 2026: trung vị", "20,0", f["pay"].median())
    c.num("C6.pay.2026.n", DOC, "n", "109", len(f))
    f = f[f["role"] == "Data Analyst"]
    c.num("C6.pay.DA2026", DOC, "DA người mới 2026: trung vị", "13,0", f["pay"].median())
    c.num("C6.pay.DA2026.n", DOC, "n", "39", len(f))
