"""reports/results/notes_market.md: trend scope, source group A, 2022-2025."""

from __future__ import annotations

import checks as c
import numpy as np
import pandas as pd
from common import BANDS, D, boot_diff_ci, boot_quantile, boot_share_ci, boot_sums, pct_ci, share

DOC = "reports/results/notes_market.md"
YEARS = (2022, 2023, 2024, 2025)


def trimmed_geo(values) -> float:
    v = np.sort(np.log(np.asarray(values, float)))
    k = int(len(v) * 0.1)
    return float(np.exp(v[k : len(v) - k].mean()))


def med_ci(f: pd.DataFrame, col="pay"):
    return pct_ci(boot_quantile(f["cid"], f[col]))


def change(f: pd.DataFrame, col="pay", real=False, stat=np.median) -> float:
    a, b = (f.loc[f["year"] == y, col] for y in (2022, 2025))
    ratio = stat(b) / stat(a)
    if real:
        ratio /= D.price[2025] / D.price[2022]
    return 100 * (ratio - 1)


def median_change_ci(f: pd.DataFrame, col="pay"):
    m22 = boot_quantile(f["cid"], f[col], keep=(f["year"] == 2022).to_numpy())
    m25 = boot_quantile(f["cid"], f[col], keep=(f["year"] == 2025).to_numpy())
    r = m25 / m22
    return pct_ci(100 * (r - 1)), pct_ci(100 * (r / (D.price[2025] / 100) - 1))


def dedupe_variants(t: pd.DataFrame):
    once = t.drop_duplicates(["year", "company", "title"])
    top = t["cid"].value_counts()
    big = set(top.index[: max(1, round(0.01 * len(top)))])
    return once, t[~t["cid"].isin(big)]


def b1() -> None:
    t = D.p[D.p["trend"]]
    s = t[t["pay_ok"]]
    c.num("B.n", DOC, "Số tin phạm vi xu hướng", "484.159", len(t))
    rows = {
        2022: ("83.606", "10,95", "10,82", "10,95", "8,37", "13,23", "10,95", "11,00", "10,69"),
        2023: ("115.589", "10,95", "10,95", "11,22", "8,94", "14,14", "10,61", "11,50", "11,34"),
        2024: ("139.315", "11,62", "11,40", "11,83", "9,17", "14,70", "10,86", "12,00", "11,74"),
        2025: ("138.564", "11,83", "11,29", "12,25", "9,49", "15,26", "10,70", "12,25", "11,91"),
    }
    for y, (n, m, lo, hi, q1, q3, real, ari, trim) in rows.items():
        f = s[s["year"] == y]
        code = f"B1.{y}"
        c.num(f"{code}.n", DOC, f"Tin có lương {y}", n, len(f))
        c.num(f"{code}.med", DOC, f"Trung vị {y}", m, f["pay"].median())
        c.interval(f"{code}.ci", DOC, f"Khoảng trung vị {y}", lo, hi, med_ci(f), "money")
        c.nums(f"{code}.q", DOC, f"Nửa giữa {y}", [q1, q3], f["pay"].quantile([0.25, 0.75]))
        c.num(f"{code}.real", DOC, f"Trung vị thực {y}", real, f["pay"].median() / D.price[y] * 100)
        c.num(f"{code}.ari", DOC, f"Trung điểm số học {y}", ari, f["pay_mid"].median())
        c.num(f"{code}.trim", DOC, f"Trung bình cắt {y}", trim, trimmed_geo(f["pay"]))
    c.nums(
        "B1.cpi",
        DOC,
        "Chỉ số giá 2022–2025",
        ["100,00", "103,25", "106,99", "110,53"],
        [D.price[y] for y in YEARS],
    )
    for code, col, stat, nom, real, nci, rci in (
        ("med", "pay", np.median, "8,0", "−2,3", ("3,1", "11,8"), ("−6,8", "1,1")),
        ("ari", "pay_mid", np.median, "11,4", "0,8", ("4,5", "13,6"), ("−5,4", "2,8")),
        ("trim", "pay", trimmed_geo, "11,4", "0,8", ("8,3", "14,2"), ("−2,0", "3,4")),
    ):
        c.num(
            f"B1.chg.{code}.nom",
            DOC,
            f"Thay đổi danh nghĩa, {code}",
            nom,
            change(s, col, False, stat),
        )
        c.num(
            f"B1.chg.{code}.real", DOC, f"Thay đổi thực, {code}", real, change(s, col, True, stat)
        )
        if code == "trim":
            c.skipped(
                "B1.chg.trim.ci",
                DOC,
                "Khoảng của trung bình cắt",
                "8,3–14,2; −2,0–3,4",
                "bootstrap trung bình cắt không viết lại",
            )
            continue
        got = median_change_ci(s, col)
        c.interval(f"B1.chg.{code}.nomci", DOC, f"Khoảng danh nghĩa, {code}", *nci, got[0], "pct")
        c.interval(f"B1.chg.{code}.realci", DOC, f"Khoảng thực, {code}", *rci, got[1], "pct")
    once, small = dedupe_variants(s)
    c.num(
        "B1.rob.once",
        DOC,
        "Trung vị thực, mỗi công ty–tiêu đề một lần",
        "−2,3",
        change(once, real=True),
    )
    c.num(
        "B1.rob.top1",
        DOC,
        "Trung vị thực, bỏ 1% công ty đăng nhiều nhất",
        "−2,3",
        change(small, real=True),
        "cách hiểu: 1% công ty nhiều tin lương nhất 2022–2025",
    )
    reposts(t, s)
    composition(s)
    disclosure(t)


def reposts(t: pd.DataFrame, s: pd.DataFrame) -> None:
    f = s[s["year"] == 2025]
    again = np.repeat(f["pay_mid"].to_numpy(), f["copies"].to_numpy())
    w = DOC + " B1, 12,50"
    c.num("B1.rep.med", w, "Trung vị số học tính cả đăng lại", "12,50", np.median(again))
    c.num("B1.rep.below", w, "Sau khử trùng: % dưới 12,25", "49,98", share(f["pay_mid"] < 12.25))
    c.num(
        "B1.rep.upto",
        w,
        "Sau khử trùng: % từ 12,25 trở xuống",
        "50,03",
        share(f["pay_mid"] <= 12.25),
    )
    c.num("B1.rep.upto_all", w, "Cả đăng lại: % từ 12,25 trở xuống", "49,52", share(again <= 12.25))
    real = 100 * (
        np.median(again)
        / np.median(
            np.repeat(
                s.loc[s["year"] == 2022, "pay_mid"].to_numpy(),
                s.loc[s["year"] == 2022, "copies"].to_numpy(),
            )
        )
        / (D.price[2025] / 100)
        - 1
    )
    c.num("B1.rep.real", w, "Lương thực khi đếm cả đăng lại (%)", "2,8", real)
    geo = np.repeat(f["pay"].to_numpy(), f["copies"].to_numpy())
    c.num("B1.rep.geo", w, "Trung vị hình học không đổi", "11,83", np.median(geo))


def composition(s: pd.DataFrame) -> None:
    f = s[s["year"].isin([2022, 2025])]
    logreal = np.log(f["pay"] / (f["year"].map(D.price) / 100))
    plain = 100 * (
        np.exp(logreal[f["year"] == 2025].mean() - logreal[f["year"] == 2022].mean()) - 1
    )
    c.num("B1.comp.none", DOC, "Trung bình hình học thực, không giữ gì", "0,1", plain)
    c.unclear(
        "B1.comp.held",
        DOC,
        "Giữ kinh nghiệm / ngành / cả hai",
        "−1,0; −1,1; −2,4",
        "thiết kế không nói cách chuẩn hóa cơ cấu và không định nghĩa nhóm ngành",
    )
    rows = {
        BANDS[1]: ("8,49", "10,06", "7,3", "−0,9", "14,4", "0,6"),
        BANDS[2]: ("9,17", "10,95", "8,1", "−1,4", "10,8", "1,8"),
        BANDS[3]: ("12,00", "12,25", "−7,7", "−9,5", "−6,4", "−1,1"),
        BANDS[4]: ("16,43", "17,32", "−4,6", "−8,6", "−1,3", "−3,3"),
    }
    trim_ci = {
        BANDS[1]: "−5,7–7,5",
        BANDS[2]: "−3,0–7,9",
        BANDS[3]: "−2,1–0,1",
        BANDS[4]: "−5,0–−1,6",
    }
    for band, (a, b, real, lo, hi, trim) in rows.items():
        g = f[f["band"] == band]
        code = f"B1.band.{band[:2]}"
        c.nums(
            code,
            DOC,
            f"Trung vị {band}: 2022, 2025",
            [a, b],
            [g.loc[g["year"] == y, "pay"].median() for y in (2022, 2025)],
        )
        c.num(f"{code}.real", DOC, f"Thay đổi trung vị thực {band}", real, change(g, real=True))
        c.interval(f"{code}.ci", DOC, f"Khoảng {band}", lo, hi, median_change_ci(g)[1], "pct")
        c.num(
            f"{code}.trim",
            DOC,
            f"Trung bình cắt thực {band}",
            trim,
            change(g, real=True, stat=trimmed_geo),
        )
        c.skipped(
            f"{code}.trimci",
            DOC,
            f"Khoảng trung bình cắt {band}",
            trim_ci[band],
            "bootstrap trung bình cắt không viết lại",
        )


def disclosure(t: pd.DataFrame) -> None:
    w = DOC + " B1, tin đọc được lương"
    for code, status, a, b, diff, lo, hi in (
        ("ok", "ok", "99,7", "97,6", "−2,1", "−2,5", "−1,7"),
        ("zero", "not_disclosed", "0,3", "2,2", "1,9", "1,5", "2,4"),
        ("imp", "implausible", "0,0", "0,2", "0,2", "0,1", "0,2"),
    ):
        hit = t["salary_status"] == status
        got = [share(hit[t["year"] == y]) for y in (2022, 2025)]
        c.nums(
            f"B1.disc.{code}",
            w,
            f"Tỷ lệ {status}: 2022, 2025, chênh",
            [a, b, diff],
            got + [got[1] - got[0]],
        )
        ci = boot_diff_ci(t["cid"], hit, t["year"] == 2025, hit, t["year"] == 2022)
        c.interval(f"B1.disc.{code}.ci", w, f"Khoảng {status}", lo, hi, ci, "pct")
    zero = t["salary"] == "0 VND"
    c.nums(
        "B1.disc.zero_n",
        w,
        "Số tin 0 VND 2022, 2025",
        ["234", "3.128"],
        [int((zero & (t["year"] == y)).sum()) for y in (2022, 2025)],
    )
    c.nums(
        "B1.disc.n",
        w,
        "n 2022, 2025",
        ["83.841", "141.908"],
        [int((t["year"] == y).sum()) for y in (2022, 2025)],
    )


def b2() -> None:
    s = D.p[D.p["trend"] & D.p["pay_ok"]]
    rows = {
        BANDS[1]: [
            ("8,49", "25.891"),
            ("9,80", "28.249"),
            ("10,25", "35.114"),
            ("10,06", "39.697"),
        ],
        BANDS[2]: [
            ("9,17", "14.128"),
            ("9,80", "18.936"),
            ("10,25", "21.270"),
            ("10,95", "21.836"),
        ],
        BANDS[3]: [
            ("12,00", "36.448"),
            ("11,62", "56.858"),
            ("12,25", "68.470"),
            ("12,25", "63.581"),
        ],
        BANDS[4]: [
            ("16,43", "7.139"),
            ("16,73", "11.546"),
            ("16,43", "14.460"),
            ("17,32", "13.449"),
        ],
    }
    for band, cells in rows.items():
        for y, (med, n) in zip(YEARS, cells, strict=True):
            f = s[(s["year"] == y) & (s["band"] == band)]
            c.num(f"B2.{band[:2]}.{y}", DOC, f"Trung vị {band} {y}", med, f["pay"].median())
            c.num(f"B2.{band[:2]}.{y}.n", DOC, f"n {band} {y}", n, len(f))
    for band, lo, hi in zip(
        BANDS[1:],
        ("9,80", "10,25", "12,25", "17,32"),
        ("10,82", "10,95", "12,25", "17,32"),
        strict=True,
    ):
        f = s[(s["year"] == 2025) & (s["band"] == band)]
        c.interval(f"B2.ci.{band[:2]}", DOC, f"Khoảng 2025 {band}", lo, hi, med_ci(f), "money")
    c.unclear(
        "B2.industry",
        DOC,
        "Bảng lương theo 12 nhóm ngành 2025 và tỷ trọng nhóm ngành (10,4%→17,5%; 14,5%→1,8%)",
        "bảng 12 dòng",
        "thiết kế không định nghĩa cách gom ngành gốc thành 12 nhóm",
    )
    t = D.p[D.p["trend"]]
    ind = t["job_industry"].fillna("").str.lower()
    for code, name, pubs in (
        ("ldpt", "lao động phổ thông", ["0", "1.243", "7.552", "11.148"]),
        ("vanhanh", "vận hành - bảo trì", ["3", "5.699", None, None]),
        ("dien", "điện - điện tử", ["1", "1.115", None, None]),
    ):
        first = ind.str.split(r"[,/|;]").str[0].str.strip()
        counts_any = [
            int((ind.str.contains(name, regex=False) & (t["year"] == y)).sum()) for y in YEARS
        ]
        counts_first = [int((first.str.startswith(name) & (t["year"] == y)).sum()) for y in YEARS]
        for i, pub in enumerate(pubs):
            if pub is not None:
                c.num(
                    f"B2.ind.{code}.{YEARS[i]}",
                    DOC,
                    f"Tin ngành '{name}' {YEARS[i]}",
                    pub,
                    counts_first[i],
                    f"theo ngành ghi đầu tiên; tin có nhắc ngành: {counts_any[i]}",
                )


def b3() -> None:
    p = D.p
    t = p[p["trend"]]
    title = t["entry_from_experience"] | t["entry_from_title"] | t["entry_from_job_type"]
    for y, n, field, mid, full, lo, hi in (
        (2022, "83.841", "0,0", "3,5", "14,2", "13,4", "15,1"),
        (2023, "116.807", "0,0", "3,8", "13,1", "12,4", "13,8"),
        (2024, "141.603", "0,0", "4,3", "12,8", "11,8", "13,6"),
        (2025, "141.908", "0,0", "4,0", "15,7", "13,2", "18,9"),
    ):
        m = t["year"] == y
        f = t[m]
        c.num(f"B3.{y}.n", DOC, f"Số tin {y}", n, len(f))
        c.nums(
            f"B3.{y}",
            DOC,
            f"Người mới {y}: ô kinh nghiệm, +tiêu đề/loại, +nội dung",
            [field, mid, full],
            [share(f["entry_from_experience"]), share(title[m]), share(f["is_entry_level"])],
        )
        c.interval(
            f"B3.{y}.ci",
            DOC,
            f"Khoảng tỷ lệ người mới {y}",
            lo,
            hi,
            boot_share_ci(f["cid"], f["is_entry_level"]),
            "pct",
        )
    c.num(
        "B3.khong",
        DOC,
        "Số lần ghi 'Không' trong A 2022–2025",
        "2",
        int((t["experience_level"] == "Không").sum()),
    )
    c.num(
        "B3.duoi1",
        DOC,
        "Số lần ghi 'Dưới 1 năm' trong A",
        "0",
        int((t["experience_level"] == "Dưới 1 năm").sum()),
    )
    for g, pub, n in (("B", "43,3", "20.480"), ("C", "22,7", "3.646")):
        f = p[(p["grp"] == g) & p["year"].between(2022, 2025)]
        c.num(
            f"B3.field.{g}",
            DOC,
            f"Người mới theo ô kinh nghiệm, {g}",
            pub,
            share(f["entry_from_experience"]),
        )
        c.num(f"B3.field.{g}.n", DOC, f"n nhóm {g}", n, len(f))
    one = p["band"] == BANDS[1]
    text = p["entry_from_text"].fillna(False).astype(bool)
    # Only postings whose text was evaluated (experience exactly one year) form the denominator.
    read = one & p["entry_from_text"].notna()
    for code, mask, pub, n in (
        ("A", read & p["trend"], "41,5", "129.585"),
        ("moi", read, "37,9", "146.642"),
        ("B", read & (p["grp"] == "B") & p["year"].between(2022, 2025), "5,4", "6.703"),
    ):
        c.num(
            f"B3.one.{code}",
            DOC,
            f"Tin '1 năm' nhận người mới ({code})",
            pub,
            share(text[mask]),
        )
        c.num(f"B3.one.{code}.n", DOC, f"n tin '1 năm' ({code})", n, int(mask.sum()))
    v = [share(t.loc[t["year"] == y, "is_entry_level"]) for y in (2022, 2025)]
    c.num("B3.chg", DOC, "Thay đổi tỷ lệ người mới (điểm %)", "1,4", v[1] - v[0])
    c.interval(
        "B3.chg.ci",
        DOC,
        "Khoảng",
        "−1,1",
        "4,7",
        boot_diff_ci(
            t["cid"], t["is_entry_level"], t["year"] == 2025, t["is_entry_level"], t["year"] == 2022
        ),
        "pct",
    )
    top = t["cid"].value_counts()
    small = t[~t["cid"].isin(set(top.index[: round(0.01 * len(top))]))]
    v = [share(small.loc[small["year"] == y, "is_entry_level"]) for y in (2022, 2025)]
    c.nums(
        "B3.top1",
        DOC,
        "Bỏ 1% công ty lớn: 2022, 2025, chênh",
        ["14,8", "13,5", "−1,3"],
        [v[0], v[1], v[1] - v[0]],
        "cách hiểu: 1% công ty nhiều tin nhất trong phạm vi xu hướng",
    )
    entry_salary(t)


def entry_salary(t: pd.DataFrame) -> None:
    c.unclear(
        "B3.industry",
        DOC,
        "Bảng người mới theo ngành (12 dòng) và '10 trên 12 ngành'",
        "bảng 12 dòng",
        "nhóm ngành không được định nghĩa trong thiết kế",
    )
    s = t[t["pay_ok"]]
    f = s[s["year"] == 2025]
    e, o = f[f["is_entry_level"]], f[~f["is_entry_level"]]
    c.nums(
        "B3.pay",
        DOC,
        "Lương người mới / tin khác / chênh 2025",
        ["9,80", "12,25", "−2,45"],
        [e["pay"].median(), o["pay"].median(), e["pay"].median() - o["pay"].median()],
    )
    c.nums("B3.pay.n", DOC, "n người mới / khác 2025", ["21.963", "116.601"], [len(e), len(o)])
    a = boot_quantile(f["cid"], f["pay"], keep=f["is_entry_level"].to_numpy())
    b = boot_quantile(f["cid"], f["pay"], keep=~f["is_entry_level"].to_numpy())
    c.interval("B3.pay.ci", DOC, "Khoảng chênh", "−3,76", "−2,05", pct_ci(a - b), "money")
    c.num(
        "B3.pay.trim",
        DOC,
        "Chênh theo trung bình cắt",
        "−3,08",
        trimmed_geo(e["pay"]) - trimmed_geo(o["pay"]),
    )
    c.text(
        "B3.pay.direction",
        DOC,
        "Tin người mới ghi thấp hơn ở cả 4 năm",
        "True",
        str(
            all(
                s.loc[(s["year"] == y) & s["is_entry_level"], "pay"].median()
                < s.loc[(s["year"] == y) & ~s["is_entry_level"], "pay"].median()
                for y in YEARS
            )
        ),
    )


def b4() -> None:
    t = D.p[D.p["trend"]]
    pv = D.prov.merge(t[["id", "cid", "year"]], on="id")
    cities = ["TP. Hồ Chí Minh", "Hà Nội"]
    wide = {}
    for name in cities + ["unknown", "Đồng Nai", "Tây Ninh", "Đà Nẵng"]:
        wide[name] = (
            t["id"]
            .map(pv[pv["province"] == name].groupby("id")["weight"].sum())
            .fillna(0)
            .to_numpy()
        )
    two = wide[cities[0]] + wide[cities[1]]
    known = 1 - wide["unknown"]
    for y, hcm, hn, both, both_known, unk, n in (
        (2022, "55,7", "28,5", "84,2", "86,1", "2,3", "83.841"),
        (2023, "57,8", "27,0", "84,8", "86,0", "1,3", "116.807"),
        (2024, "54,9", "24,9", "79,8", "82,9", "3,8", "141.603"),
        (2025, "56,4", "24,2", "80,7", "84,4", "4,4", "141.908"),
    ):
        m = (t["year"] == y).to_numpy()
        c.nums(
            f"B4.{y}",
            DOC,
            f"Tỉnh {y}: HCM, HN, hai TP, hai TP (có tỉnh), không rõ",
            [hcm, hn, both, both_known, unk],
            [
                share(wide[cities[0]][m]),
                share(wide[cities[1]][m]),
                share(two[m]),
                100 * two[m].sum() / known[m].sum(),
                share(wide["unknown"][m]),
            ],
        )
        c.num(f"B4.{y}.n", DOC, f"n {y}", n, int(m.sum()))
    for name, pub, lo, hi in (
        (cities[0], "56,2", "54,2", "58,4"),
        (cities[1], "25,8", "24,1", "27,7"),
        ("Đồng Nai", "2,2", "1,9", "2,4"),
        ("Tây Ninh", "2,1", "1,8", "2,4"),
        ("Đà Nẵng", "1,9", "1,7", "2,0"),
    ):
        c.num(f"B4.pool.{name}", DOC, f"Gộp 2022–2025: {name}", pub, share(wide[name]))
        s = boot_sums(t["cid"], np.c_[wide[name], np.ones(len(t))])
        c.interval(
            f"B4.pool.{name}.ci",
            DOC,
            f"Khoảng {name}",
            lo,
            hi,
            pct_ci(100 * s[:, 0] / s[:, 1]),
            "pct",
        )
    for code, base, pub, lo, hi in (
        ("all", np.ones(len(t)), "−3,5", "−6,1", "−0,6"),
        ("known", known, "−1,7", "−4,5", "1,0"),
    ):
        a, b = ((t["year"] == y).to_numpy(float) for y in (2022, 2025))
        v = [(two * m).sum() / (base * m).sum() for m in (a, b)]
        c.num(
            f"B4.chg.{code}", DOC, f"Thay đổi phần hai thành phố ({code})", pub, 100 * (v[1] - v[0])
        )
        s = boot_sums(t["cid"], np.c_[two * b, base * b, two * a, base * a])
        c.interval(
            f"B4.chg.{code}.ci",
            DOC,
            "Khoảng",
            lo,
            hi,
            pct_ci(100 * (s[:, 0] / s[:, 1] - s[:, 2] / s[:, 3])),
            "pct",
        )
    province_salary(t)


def province_salary(t: pd.DataFrame) -> None:
    f = t[t["pay_ok"] & (t["year"] == 2025)]
    m = D.prov[D.prov["province"] != "unknown"].merge(f[["id", "cid", "pay"]], on="id")
    g = m.groupby("province")["pay"]
    for name, n, med, lo, hi in (
        ("Quảng Ninh", "280", "13,73", "12,25", "14,70"),
        ("Hà Nội", "35.642", "12,25", "10,95", "12,65"),
        ("Bắc Ninh", "1.702", "12,25", "12,25", "12,69"),
        ("Hải Phòng", "1.675", "12,25", "12,12", "13,42"),
        ("TP. Hồ Chí Minh", "81.132", "11,62", "10,95", "11,96"),
        ("Đà Nẵng", "2.496", "10,95", "10,39", "10,95"),
        ("Cần Thơ", "1.048", "9,80", "9,80", "11,22"),
        ("Đồng Tháp", "540", "9,80", "9,80", "10,95"),
    ):
        x = m[m["province"] == name]
        c.num(f"B4.pay.{name}.n", DOC, f"Lương tỉnh {name}: n", n, len(x))
        c.num(f"B4.pay.{name}", DOC, f"Trung vị {name}", med, x["pay"].median())
        c.interval(f"B4.pay.{name}.ci", DOC, f"Khoảng {name}", lo, hi, med_ci(x), "money")
    c.num("B4.pay.count", DOC, "Số tỉnh đủ 30 tin có lương", "32", int((g.size() >= 30).sum()))
    top = f["cid"].value_counts()
    small = set(top.index[: round(0.01 * len(top))])
    th = m[m["province"] == "Thanh Hóa"]
    c.nums(
        "B4.pay.thanhhoa",
        DOC,
        "Thanh Hóa: mọi công ty, bỏ 1% lớn nhất",
        ["13,96", "12,25"],
        [th["pay"].median(), th.loc[~th["cid"].isin(small), "pay"].median()],
    )
