"""Section 4 control numbers, the traps J1-J17 and the early figures of section 7."""

from __future__ import annotations

import hashlib

import checks as c
from common import ROOT, D, share

DOC = "docs/SYSTEM_DESIGN.md"


def control_table() -> None:
    raw = D.raw
    where = f"{DOC} §4, số kiểm soát"
    expected = {
        2022: ["111.033", "103.948", "90.362", "20.338", "333"],
        2023: ["129.674", "117.337", "129.138", "483", "53"],
        2024: ["159.049", "141.722", "158.930", "104", "15"],
        2025: ["160.386", "145.278", "157.010", "90", "3.286"],
        2026: ["46.736", "46.378", "6.237", "18.929", "21.570"],
        "tổng": ["606.878", "554.663", "541.677", "39.944", "25.257"],
    }
    for year, values in expected.items():
        r = raw if year == "tổng" else raw[raw["year"] == year]
        got = [len(r), int(r["kept"].sum())] + [int((r["grp"] == g).sum()) for g in "ABC"]
        for name, pub, val in zip(("gốc", "khử trùng", "A", "B", "C"), values, got, strict=True):
            c.num(f"S4.{year}.{name}", where, f"Số tin {name}, {year}", pub, val)
    for name, pub in (
        ("tinix.parquet", ("4d5e11b5", "f834")),
        ("VietJobs.csv", ("85862b06", "d477")),
    ):
        digest = hashlib.sha256((ROOT / "data/raw" / name).read_bytes()).hexdigest()
        c.text(
            f"S4.sha.{name}",
            f"{DOC} §4",
            f"SHA-256 của {name} (đầu…cuối)",
            f"{pub[0]}…{pub[1]}",
            f"{digest[:8]}…{digest[-4:]}",
        )


def traps() -> None:
    raw, p = D.raw, D.p
    w = f"{DOC} §4, bẫy"
    a = [share(raw.loc[raw["year"] == y, "grp"] == "A") for y in range(2022, 2027)]
    c.num("J1.min", w, "Nhóm A thấp nhất 2022–2025 (%, tin gốc)", "81", round(min(a[:4])))
    c.num("J1.max", w, "Nhóm A cao nhất 2022–2025 (%)", "99,9", max(a[:4]))
    c.num("J1.2026", w, "Nhóm A năm 2026 (%)", "13", a[4])
    rate = lambda f, y: 1e4 * f.loc[f["year"] == y, "data_ai"].mean()  # noqa: E731
    note = "số thăm dò ban đầu (lọc theo tiêu đề thô); số cuối ở source_shift.md"
    c.num("J2.gop2022", w, "Gộp 2022, trên 10.000", "6,4", rate(p, 2022), note)
    c.num("J2.gop2026", w, "Gộp 2026, trên 10.000", "144", rate(p, 2026), note)
    c.num("J2.A2022", w, "Trong A 2022", "6,7", rate(p[p["grp"] == "A"], 2022), note)
    c.num("J2.A2025", w, "Trong A 2025", "10,2", rate(p[p["grp"] == "A"], 2025), note)
    masked = raw["salary"].fillna("").str.strip().str.lower()
    disclosed = masked.str.contains(r"[1-9]")
    for g, pub in zip("ABC", ("98,6", "98,8", "58,4"), strict=True):
        c.num(
            f"J3.{g}",
            w,
            f"Công khai lương nhóm {g} (%, tin gốc)",
            pub,
            share(disclosed[raw["grp"] == g]),
            "cách hiểu: ô lương có số khác 0",
        )
    c.num("J4", w, "Dòng trùng trong cùng năm", "52.215", len(raw) - int(raw["kept"].sum()))
    c.num("J6.0vnd", w, "Tin ghi 0 VND (gốc)", "7.491", int((masked == "0 vnd").sum()))
    c.num(
        "J6.capnhat",
        w,
        "Tin 'Đang cập nhật' (gốc)",
        "7.067",
        int((masked == "đang cập nhật").sum()),
    )
    lo, hi = p["salary_min"].astype(float), p["salary_max"].astype(float)
    two = p["pay_ok"] & (lo > 0)
    c.num(
        "J7",
        w,
        "Phân vị 95 của max/min",
        "3,3",
        float((hi[two] / lo[two]).quantile(0.95)),
        "tính trên tin đã khử trùng có lương so được",
    )
    cut = raw.loc[raw["grp"] == "A", "salary"].str.extract(r"^([\d.]+) - ([\d.]+) VND$")
    low, high = (cut[i].str.replace(".", "", regex=False).astype(float) for i in (0, 1))
    c.num("J8.tren200", w, "A: max trên 200 triệu (tin gốc)", "413", int((high > 2e8).sum()))
    c.num(
        "J8.duoi1",
        w,
        "A: max dưới 1 triệu (tin gốc)",
        "153",
        int(((high < 1e6) & (high > 0)).sum()),
    )
    c.num("J8.minmax", w, "A: min > max (tin gốc)", "3", int((low > high).sum()))
    one_year = p["experience_level"] == "1 năm"
    c.num(
        "J9",
        w,
        "Tin '1 năm' có câu nhận người chưa có kinh nghiệm (%)",
        "27,5",
        share(p.loc[one_year, "entry_from_text"].fillna(False).astype(bool)),
        "mọi nguồn, đã khử trùng; số thăm dò, số cuối là 37,9% mọi nguồn",
    )
    loc = (
        D.con.sql(
            f"select year, avg(contains(location, '|')::int) s from "
            f"'{(ROOT / 'data/raw/tinix.parquet').as_posix()}' group by 1"
        )
        .df()
        .set_index("year")["s"]
    )
    c.num("J11.2022", w, "Tin có dấu gạch đứng, 2022 (%)", "0", 100 * loc[2022])
    c.num("J11.2024", w, "Tin có dấu gạch đứng, 2024 (%)", "82", 100 * loc[2024])
    unknown = set(D.prov.loc[D.prov["province"] == "unknown", "id"])
    u = p["id"].isin(unknown)
    for y in range(2022, 2027):
        add = "phụ thuộc bộ đọc tỉnh: đây là tỷ lệ CÒN LẠI sau khi dò quận huyện"
        c.add(
            f"J12.{y}",
            w,
            f"Tỷ lệ tin không đọc được tỉnh {y} (%)",
            "dưới 1" if y == 2026 else "8 đến 10",
            round(share(u[p["year"] == y]), 2),
            "",
            c.UNCLEAR,
            "J12 nói về tên tỉnh trong địa chỉ trước khi dò quận, huyện; " + add,
        )
    c.skipped(
        "J15",
        w,
        "Tin có số điện thoại (%)",
        "1,5",
        "cần quét nội dung bằng mẫu số điện thoại không được định nghĩa; không quét",
    )
    for y, pub in zip((2022, 2023, 2024), ("71", "66", "125"), strict=True):
        c.num(
            f"J16.{y}",
            w,
            f"Tin Data/AI {y}",
            pub,
            int((p["year"].eq(y) & p["data_ai"]).sum()),
            "số thăm dò đếm tin thô theo tiêu đề; số cuối đã khử trùng: 65, 72, 126",
        )


def early_signals() -> None:
    p = D.p
    w = f"{DOC} §7, tín hiệu ban đầu"
    t = p[p["trend"] & p["pay_ok"]]
    m22, m25 = (t.loc[t["year"] == y, "pay"].median() for y in (2022, 2025))
    note = "§7 ghi rõ là tín hiệu ban đầu; số cuối: 10,95 lên 11,83, tăng 8,0%"
    c.num("S7.2022", w, "Trung vị A 2022", "11,0", m22, note)
    c.num("S7.2025", w, "Trung vị A 2025", "12,5", m25, note)
    c.num("S7.change", w, "Mức tăng (%)", "13,6", 100 * (m25 / m22 - 1), note)
    c.num("S7.cpi", w, "Giá tiêu dùng tăng 2022–2025 (%)", "10,5", D.price[2025] - 100)
    ai26 = D.ai[D.ai["year"] == 2026]
    s = D.skills[D.ai["year"].to_numpy() == 2026]
    with_req = ai26["has_req"].to_numpy()
    for skill, pub in (("Python", "62"), ("SQL", "48"), ("Power BI", "26"), ("Excel", "19")):
        c.num(
            f"S7.{skill}",
            w,
            f"Data/AI 2026 nhắc {skill} (%)",
            pub,
            share(s[skill][with_req]),
            "§7 ghi rõ là số thô trên tiêu đề chưa lọc",
        )
    every = p[p["data_ai"]]
    c.num(
        "S7.luong",
        w,
        "Tin Data/AI có lương đọc được",
        "780",
        int((every["salary_status"] == "ok").sum()),
        "số xấp xỉ ban đầu",
    )
    c.num("S7.tong", w, "Tin Data/AI", "1.270", len(every), "số xấp xỉ ban đầu")
