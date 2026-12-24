"""Every figure about postings that ask for exactly one year of experience.

Only postings whose text was evaluated form the denominator. A posting asking for a range such
as "1 - 2 years" sits in the same experience band but its text is never read.
"""

from __future__ import annotations

import checks as c
import pandas as pd
from common import ALL, BANDS, PUBLISHED, RESULTS, D, boot_share_ci, share, wilson

PAGE = "web trang 1 (overview.py, one_year)"
ROLE_PAGE = "web trang 2 (roles.py, one_year)"
REPORT = "reports/fresher_data_2026.md §3"
FLAG = {"text": "entry_from_text", "all_signals": "is_entry_level"}
ROLES = ("Data Analyst", "AI/ML Engineer", "Data Engineer", "Data Scientist")


def read(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[(frame["band"] == BANDS[1]) & frame["entry_from_text"].notna()]


def cell(frame: pd.DataFrame, flag: str) -> dict:
    hit = frame[flag].astype(bool)
    k, n = int(hit.sum()), len(frame)
    low, high = wilson(k, n)
    company = boot_share_ci(frame["cid"], hit)
    return {
        "count": k,
        "n": n,
        "share": k / n,
        "wilson_low": low / 100,
        "wilson_high": high / 100,
        "company": company,
    }


def source_cell(scope: str, source: str, period: str, counting: str) -> dict:
    p = D.p
    first, last = (int(x) for x in period.split("-"))
    f = p[p["year"].between(first, last) & (p["grp"] == source)]
    if scope == "data_ai":
        f = f[f["data_ai"]]
    return cell(read(f), FLAG[counting])


def vi(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def table(path, key_columns: list[str], recompute, note: str = "") -> None:
    """Every point value and every company interval of one result table."""
    frame = pd.read_csv(path, encoding="utf-8")
    name = path.relative_to(path.parents[2]).as_posix()
    bad, cells = [], 0
    for i, row in frame.iterrows():
        got = recompute(row)
        label = ".".join(str(row[k]) for k in key_columns)
        for col in ("count", "n", "share", "wilson_low", "wilson_high", "role_share_of_all"):
            if col in row and col in got and pd.notna(row[col]):
                cells += 1
                if abs(float(row[col]) - got[col]) > 1e-4:
                    bad.append(f"dòng {i} cột {col}")
        c.interval(
            f"Y.{path.stem}.{label}.ci",
            name,
            "Khoảng theo công ty (%)",
            vi(100 * row["company_low"]),
            vi(100 * row["company_high"]),
            got["company"],
            "pct",
        )
    c.add(
        f"Y.{path.stem}.all",
        name,
        f"Mọi ô giá trị điểm được tính lại ({len(frame)} dòng)",
        f"{cells} ô",
        f"{len(bad)} ô lệch",
        "0,0001",
        c.MATCH if not bad else c.DIFF,
        "; ".join(bad[:5]) or note,
    )


def sensitivity_pool(scenario: str) -> pd.DataFrame:
    a = D.ai
    if scenario.startswith("drop_"):
        return a[a["grp"] != scenario[-1]]
    if scenario.startswith("only_"):
        return a[a["year"] == int(scenario[-4:])]
    if scenario == "one_per_company_title":
        # Duplicates are removed inside the one-year pool. Removing them over all Data/AI
        # postings first gives 20/107 instead of 21/113: the order is not documented.
        return read(a).sort_values("id").drop_duplicates(["company", "title"])
    if scenario != "all":
        raise ValueError(f"unknown scenario {scenario}")
    return a


def sensitivity_cell(row) -> dict:
    pool = read(sensitivity_pool(row["scenario"]))
    part = pool if row["group"] == ALL else pool[pool["role"] == row["group"]]
    return cell(part, "is_entry_level") | {"role_share_of_all": len(part) / len(pool)}


def missing_cells() -> None:
    """A group with 30 or more postings must not be left out of the sensitivity table."""
    path = RESULTS / "c_entry_one_year.csv"
    frame = pd.read_csv(path, encoding="utf-8")
    missing = []
    for scenario in frame["scenario"].unique():
        pool = read(sensitivity_pool(scenario))
        for role in ROLES:
            present = ((frame["scenario"] == scenario) & (frame["group"] == role)).any()
            if (pool["role"] == role).sum() >= 30 and not present:
                missing.append(f"{scenario}/{role}")
    c.add(
        "Y.c_entry_one_year.missing",
        "reports/results/c_entry_one_year.csv",
        "Nhóm đủ 30 tin mà bảng bỏ sót",
        "0",
        len(missing),
        "±0",
        c.MATCH if not missing else c.DIFF,
        "; ".join(missing),
    )


def result_tables() -> None:
    for path in (
        PUBLISHED / "market_entry_one_year.csv",
        RESULTS / "c_entry_one_year_by_source.csv",
    ):
        table(
            path,
            ["scope", "source_group", "counting"],
            lambda r: source_cell(r["scope"], r["source_group"], r["period"], r["counting"]),
        )
    table(
        RESULTS / "c_entry_one_year.csv",
        ["scenario", "group"],
        sensitivity_cell,
        "one_per_company_title: bỏ trùng trong tập tin '1 năm' (thứ tự không được ghi lại)",
    )

    def role_cell(row) -> dict:
        pool = read(D.ai)
        return cell(
            pool if row["group"] == ALL else pool[pool["role"] == row["group"]], "is_entry_level"
        )

    table(PUBLISHED / "roles_entry_one_year.csv", ["group"], role_cell)
    missing_cells()


def page_one() -> None:
    """The two 2x2 tables, typed here as the page renders them."""
    published = (
        ("A", "2022-2025", "all", "text", "41,5", "53.771", "129.585"),
        ("A", "2022-2025", "all", "all_signals", "47,9", "62.086", "129.585"),
        ("A", "2022-2025", "data_ai", "text", "21,7", "13", "60"),
        ("A", "2022-2025", "data_ai", "all_signals", "58,3", "35", "60"),
        ("C", "2025-2026", "all", "text", "4,7", "117", "2.491"),
        ("C", "2025-2026", "all", "all_signals", "5,6", "139", "2.491"),
        ("C", "2025-2026", "data_ai", "text", "4,4", "4", "90"),
        ("C", "2025-2026", "data_ai", "all_signals", "4,4", "4", "90"),
    )
    intervals = {
        ("A", "text"): ("11,3", "34,4"),
        ("A", "all_signals"): ("40,6", "75,0"),
        ("C", "text"): ("1,1", "8,9"),
        ("C", "all_signals"): ("1,1", "8,9"),
    }
    found = {}
    for source, period, scope, counting, s, k, n in published:
        got = source_cell(scope, source, period, counting)
        found[source, scope, counting] = 100 * got["share"]
        code = f"W.page1.{source}.{scope}.{counting}"
        c.num(code, PAGE, "Tỷ lệ (%)", s, 100 * got["share"])
        c.num(f"{code}.k", PAGE, "Tử số", k, got["count"])
        c.num(f"{code}.n", PAGE, "Mẫu số", n, got["n"])
        if scope == "data_ai":
            low, high = intervals[source, counting]
            c.interval(f"{code}.ci", PAGE, "Khoảng", low, high, got["company"], "pct")
    order = [found["A", "data_ai", x] - found["A", "all", x] for x in ("text", "all_signals")]
    c.add(
        "W.page1.flip",
        PAGE,
        "'Đổi cách đếm thì thứ tự giữa Data/AI và mọi ngành cũng đổi' (nguồn A)",
        "đổi dấu",
        f"{order[0]:.1f}; {order[1]:.1f}",
        "dấu",
        c.MATCH if order[0] * order[1] < 0 else c.DIFF,
    )
    keys = [(s, x) for s in ("all", "data_ai") for x in ("text", "all_signals")]
    lower = all(found["C", s, x] < found["A", s, x] / 3 for s, x in keys)
    c.add(
        "W.page1.lower",
        PAGE,
        "'nguồn C: tỷ lệ thấp hơn nhiều ở cả hai nhóm'",
        "cả bốn ô",
        "cả bốn ô dưới một phần ba" if lower else "không",
        "thứ bậc",
        c.MATCH if lower else c.DIFF,
    )
    most = 100 * float((D.ai["grp"] == "C").mean())
    c.add(
        "W.page1.most",
        PAGE,
        "'nơi có phần lớn tin Data/AI hai năm này' (%)",
        "trên 50",
        round(most, 1),
        "trên 50",
        c.MATCH if most > 50 else c.DIFF,
    )


def roles_and_report() -> None:
    pool = read(D.ai)
    for code, where, role, s, k, n, low, high in (
        ("DA", REPORT, "Data Analyst", "18,6", "8", "43", "7,9", "31,0"),
        ("all", REPORT, ALL, "18,1", "21", "116", "10,2", "27,1"),
        ("AI", ROLE_PAGE, "AI/ML Engineer", "20,9", "9", "43", "8,5", "34,3"),
    ):
        part = pool if role == ALL else pool[pool["role"] == role]
        got = cell(part, "is_entry_level")
        c.num(
            f"F.one.{code}",
            where,
            f"Tin '1 năm' nhận người mới, {role} (%)",
            s,
            share(part["is_entry_level"]),
        )
        c.num(f"F.one.{code}.k", where, "Tử số", k, got["count"])
        c.num(f"F.one.{code}.n", where, "Mẫu số", n, got["n"])
        c.interval(f"F.one.{code}.ci", where, "Khoảng", low, high, got["company"], "pct")


def one_year() -> None:
    page_one()
    roles_and_report()
    result_tables()
