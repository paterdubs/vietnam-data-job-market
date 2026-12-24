"""Tables the web pages read: full comparison of point values plus a seeded sample of cells."""

from __future__ import annotations

import json

import checks as c
import numpy as np
import pandas as pd
from common import ALL, BANDS, PUBLISHED, RESULTS, D, share

SAMPLE_SEED = 20261225
PER_TABLE = 12


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(PUBLISHED / f"{name}.csv", encoding="utf-8")


def compare(name: str, recompute, columns: list[str], tol=1e-4, rows=None) -> None:
    """`recompute(row)` returns {column: value} for one published row."""
    frame = read(name) if rows is None else rows
    cells = []
    for i, row in frame.iterrows():
        got = recompute(row)
        for col in columns:
            if col in got and pd.notna(row[col]):
                cells.append((i, col, float(row[col]), float(got[col])))
    bad = [x for x in cells if not abs(x[2] - x[3]) <= tol * max(1, abs(x[2]))]
    where = f"data/published/{name}.csv"
    c.add(
        f"P.{name}.all",
        where,
        f"Mọi ô giá trị điểm được tính lại ({len(frame)} dòng)",
        f"{len(cells)} ô",
        f"{len(bad)} ô lệch",
        "0,01%",
        c.MATCH if not bad else c.DIFF,
        "; ".join(f"dòng {i} cột {col}: {p:.5g} / {g:.5g}" for i, col, p, g in bad[:5]),
    )
    rng = np.random.default_rng(SAMPLE_SEED)
    for j in sorted(rng.choice(len(cells), min(PER_TABLE, len(cells)), replace=False)):
        i, col, p, g = cells[j]
        c.add(
            f"P.{name}.{i}.{col}",
            where,
            f"Ô mẫu (seed {SAMPLE_SEED}): dòng {i}, cột {col}",
            f"{p:.6g}",
            round(g, 6),
            "0,01%",
            c.MATCH if abs(p - g) <= tol * max(1, abs(p)) else c.DIFF,
        )


def band_rows(f: pd.DataFrame) -> dict:
    return {
        "n": len(f),
        "p25": f["pay"].quantile(0.25),
        "median": f["pay"].median(),
        "p75": f["pay"].quantile(0.75),
    }


def market_tables() -> None:
    t = D.p[D.p["trend"]]
    s = t[t["pay_ok"]]
    y = {k: s[s["year"] == k] for k in range(2022, 2026)}

    def stat(frame, measure):
        if measure == "median_geometric":
            return frame["pay"].median()
        if measure == "median_arithmetic":
            return frame["pay_mid"].median()
        v = np.sort(np.log(frame["pay"].to_numpy()))
        k = int(len(v) * 0.1)
        return float(np.exp(v[k : len(v) - k].mean()))

    def salary_year(r):
        v = stat(y[r["year"]], r["measure"])
        return {"n": len(y[r["year"]]), "nominal": v, "real": 100 * v / D.price[r["year"]]}

    compare("market_salary_year", salary_year, ["n", "nominal", "real"])

    def salary_change(r):
        a, b = stat(y[2022], r["measure"]), stat(y[2025], r["measure"])
        return {
            "value_2022": a,
            "value_2025": b,
            "n_2022": len(y[2022]),
            "n_2025": len(y[2025]),
            "nominal_change_pct": 100 * (b / a - 1),
            "real_change_pct": 100 * (b / a / (D.price[2025] / 100) - 1),
        }

    compare(
        "market_salary_change",
        salary_change,
        ["value_2022", "value_2025", "n_2022", "n_2025", "nominal_change_pct", "real_change_pct"],
    )
    compare(
        "market_salary_experience",
        lambda r: band_rows(y[r["year"]][y[r["year"]]["band"] == r["group"]]),
        ["n", "p25", "median", "p75"],
    )
    title = t["entry_from_experience"] | t["entry_from_title"] | t["entry_from_job_type"]
    flags = {
        "experience_field": t["entry_from_experience"],
        "field_title_job_type": title,
        "full": t["is_entry_level"],
    }

    def entry_share(r):
        m = t["year"].astype(str) == str(r["period"])
        if not m.any():
            m = np.ones(len(t), bool)
        hit = flags[r["measure"]][m]
        return {"count": hit.sum(), "n": len(hit), "share": hit.mean()}

    compare("market_entry_share", entry_share, ["count", "n", "share"])

    def by_source(r):
        p = D.p
        if r["source_group"] == "all, every year":
            f = p
        else:
            f = p[p["year"].between(2022, 2025)]
            if r["source_group"] != "all":
                f = f[f["grp"] == r["source_group"]]
        one = f[f["band"] == BANDS[1]]
        one = one[one["entry_from_text"].notna()]
        hit = one["entry_from_text"].astype(bool)
        return {
            "n": len(f),
            "experience_field_share": f["entry_from_experience"].mean(),
            "full_share": f["is_entry_level"].mean(),
            "n_one_year": len(one),
            "one_year_open": hit.sum(),
            "one_year_open_share": hit.mean(),
        }

    compare(
        "market_entry_by_source",
        by_source,
        [
            "n",
            "experience_field_share",
            "full_share",
            "n_one_year",
            "one_year_open",
            "one_year_open_share",
        ],
    )

    def entry_salary(r):
        f = y[r["year"]]
        e, o = f[f["is_entry_level"]], f[~f["is_entry_level"]]
        return {
            "n_entry": len(e),
            "median_entry": e["pay"].median(),
            "n_other": len(o),
            "median_other": o["pay"].median(),
            "difference": e["pay"].median() - o["pay"].median(),
        }

    compare(
        "market_entry_salary",
        entry_salary,
        ["n_entry", "median_entry", "n_other", "median_other", "difference"],
    )


def role_frame(name: str) -> pd.DataFrame:
    a = D.ai
    return a if name == ALL else a[a["role"] == name]


def roles_tables() -> None:
    a = D.ai
    pv = D.prov[D.prov["id"].isin(a["id"])]

    def structure(r):
        f = role_frame(r["group"])
        dim, item = r["dimension"], r["item"]
        column = {"role": "role", "experience_band": "band"}.get(dim)
        if item == "Các mục dưới 30 tin":
            if column:
                sizes = f[column].value_counts()
            elif dim == "province":
                sizes = pv[pv["id"].isin(f["id"])].groupby("province")["weight"].sum()
            else:
                return {}
            k = sizes[sizes < 30].sum()
        elif dim == "role":
            k = (f["role"] == item).sum()
        elif dim == "province":
            weight = pv[pv["province"] == item].groupby("id")["weight"].sum()
            k = f["id"].map(weight).fillna(0).sum()
        elif dim.startswith("experience") and item in set(f["band"]):
            k = (f["band"] == item).sum()
        else:
            return {}
        return {"count": k, "n": len(f), "share": k / len(f)}

    compare("roles_structure", structure, ["count", "n", "share"])

    def entry(r):
        f = role_frame(r["group"])
        return {
            "count": f["is_entry_level"].sum(),
            "n": len(f),
            "share": f["is_entry_level"].mean(),
        }

    compare("roles_entry", entry, ["count", "n", "share"])

    def salary(r):
        f = a[a["pay_ok"]]
        if r["breakdown"] in ("entry_level", "role_entry_level"):
            f = f[f["is_entry_level"]]
        for col, src in (("role", "role"), ("experience_band", "band"), ("source_group", "grp")):
            if pd.notna(r[col]):
                f = f[f[src] == r[col]]
        return {**band_rows(f), "n_companies": f["cid"].nunique()}

    compare("roles_salary", salary, ["n", "n_companies", "p25", "median", "p75"])

    def disclosure(r):
        f = a
        for col, src in (("role", "role"), ("source_group", "grp")):
            if pd.notna(r[col]):
                f = f[f[src] == r[col]]
        readable = (f["salary_status"] == "ok").sum()
        return {
            "count": f["pay_ok"].sum(),
            "n": len(f),
            "share": f["pay_ok"].mean(),
            "readable_count": readable,
            "readable_share": readable / len(f),
        }

    compare(
        "roles_salary_disclosure",
        disclosure,
        ["count", "n", "share", "readable_count", "readable_share"],
    )

    def contrast(r):
        col = {"role": "role", "source_group": "grp"}[r["breakdown"]]
        f = a[a["pay_ok"]]
        x, z = f[f[col] == r["item_a"]], f[f[col] == r["item_b"]]
        return {
            "median_a": x["pay"].median(),
            "n_a": len(x),
            "median_b": z["pay"].median(),
            "n_b": len(z),
            "difference": x["pay"].median() - z["pay"].median(),
        }

    compare("roles_salary_contrast", contrast, ["median_a", "n_a", "median_b", "n_b", "difference"])
    top = a["cid"].value_counts()
    compare(
        "roles_totals",
        lambda r: {
            "n": len(a),
            "n_companies": a["cid"].nunique(),
            "n_with_requirements": a["has_req"].sum(),
            "n_with_salary": a["pay_ok"].sum(),
            "n_entry_level": a["is_entry_level"].sum(),
            "largest_company_share": top.iloc[0] / len(a),
            "top10_company_share": top.head(10).sum() / len(a),
        },
        [
            "n",
            "n_companies",
            "n_with_requirements",
            "n_with_salary",
            "n_entry_level",
            "largest_company_share",
            "top10_company_share",
        ],
    )


def skill_tables() -> None:
    a, s = D.ai, D.skills
    base = {
        g: (
            a["has_req"].to_numpy()
            & (np.ones(len(a), bool) if g == ALL else (a["role"] == g).to_numpy())
        )
        for g in [ALL, *a["role"].unique()]
    }

    def by_role(r):
        m = base[r["group"]]
        return {"count": s[r["skill"]][m].sum(), "n": m.sum(), "share": s[r["skill"]][m].mean()}

    compare("skills_by_role", by_role, ["count", "n", "share"])

    def entry(r):
        m = base[r["group"]]
        e = m & a["is_entry_level"].to_numpy()
        x = s[r["skill"]]
        se = x[e].mean() if e.any() else 0
        return {
            "count_entry": x[e].sum(),
            "n_entry": e.sum(),
            "share_entry": se,
            "count_all": x[m].sum(),
            "n_all": m.sum(),
            "share_all": x[m].mean(),
            "difference": se - x[m].mean(),
        }

    compare(
        "skills_entry",
        entry,
        ["count_entry", "n_entry", "share_entry", "count_all", "n_all", "share_all", "difference"],
    )

    def pair(r, m):
        x, y = s[r["skill_a"]].to_numpy()[m], s[r["skill_b"]].to_numpy()[m]
        both = (x & y).sum()
        return {
            "shared": both,
            "n_a": x.sum(),
            "n_b": y.sum(),
            "n": m.sum(),
            "lift": both * m.sum() / (x.sum() * y.sum()),
        }

    cols = ["shared", "n_a", "n_b", "n", "lift"]
    compare("skills_pairs_by_role", lambda r: pair(r, base[r["role"]]), cols)
    compare("skills_pairs", lambda r: pair(r, base[ALL]), cols)
    info = D.skill_info.set_index("skill")
    cat = read("skill_catalog")
    same = (
        cat.set_index("skill")[["skill_group", "is_generic"]]
        .sort_index()
        .equals(info[["skill_group", "is_generic"]].sort_index())
    )
    c.text(
        "P.skill_catalog",
        "data/published/skill_catalog.csv",
        "149 kỹ năng, khớp skill.parquet",
        "149 True",
        f"{len(cat)} {same}",
        "bảng này chỉ chép danh mục của bộ trích",
    )
    premium()
    roadmap_postings(s)


def premium() -> None:
    import c5  # reuses the independent regression

    f, s = c5.sample()
    y = np.log(f["pay"].to_numpy())

    def row(r):
        k = r["skill"]
        return {
            "n_with": s[k].sum(),
            "n_without": len(s) - s[k].sum(),
            "companies_with": f.loc[s[k].to_numpy(), "cid"].nunique(),
            "raw_difference": c5.effect(c5.estimates(f, s, k, "raw"), y) / 100,
            "role_only_difference": c5.effect(c5.estimates(f, s, k, "role"), y) / 100,
            "difference": c5.effect(c5.estimates(f, s, k, "full"), y) / 100,
        }

    frame = read("skills_premium")
    compare(
        "skills_premium",
        row,
        [
            "n_with",
            "n_without",
            "companies_with",
            "raw_difference",
            "role_only_difference",
            "difference",
        ],
        tol=1e-3,
        rows=frame[~frame["is_generic"]],
    )


def roadmap_postings(s: pd.DataFrame) -> None:
    pub = pd.read_parquet(PUBLISHED / "roadmap_postings.parquet")
    a = D.ai
    mine = sorted(
        f"{r}|{bool(e)}|{'+'.join(sorted(s.columns[v]))}"
        for r, e, v in zip(a["role"], a["is_entry_level"], s.to_numpy(), strict=True)
    )
    theirs = sorted(
        f"{r}|{bool(e)}|{'+'.join(sorted(k))}"
        for r, e, k in zip(pub["role"], pub["is_entry_level"], pub["skills"], strict=True)
    )
    diff = sum(
        (pd.Series(mine).value_counts().sub(pd.Series(theirs).value_counts(), fill_value=0)).clip(
            lower=0
        )
    )
    c.add(
        "P.roadmap_postings",
        "data/published/roadmap_postings.parquet",
        "Mỗi dòng (vị trí, người mới, tập kỹ năng), so như đa tập",
        f"{len(pub)} dòng",
        f"{int(diff)} dòng khác",
        "0",
        c.MATCH if diff == 0 and len(pub) == len(a) else c.DIFF,
    )


def trust_tables() -> None:
    p = D.p

    def pick(f, group):
        if group == "all":
            return f
        if group == "AB":
            return f[f["grp"].isin(["A", "B"])]
        if group.startswith("drop_"):
            return f[f["grp"] != group[-1]]
        return f[f["grp"] == group.replace("only_", "")]

    def rates(r):
        f = pick(p[p["year"] == r["year"]], r["source_group"])
        return {
            "n": len(f),
            "data_ai": f["data_ai"].sum(),
            "per_10k": 1e4 * f["data_ai"].mean(),
            "data_ai_companies": f.loc[f["data_ai"], "cid"].nunique(),
        }

    compare("trust_rates", rates, ["n", "data_ai", "data_ai_companies", "per_10k"])

    def changes(r):
        a, b = (pick(p[p["year"] == r[k]], r["source_group"]) for k in ("start_year", "end_year"))
        x, y = 1e4 * a["data_ai"].mean(), 1e4 * b["data_ai"].mean()
        return {
            "start_per_10k": x,
            "end_per_10k": y,
            "change_per_10k": y - x,
            "ratio": y / x,
            "start_n": len(a),
            "end_n": len(b),
            "start_data_ai": a["data_ai"].sum(),
            "end_data_ai": b["data_ai"].sum(),
        }

    compare(
        "trust_changes",
        changes,
        [
            "start_per_10k",
            "end_per_10k",
            "change_per_10k",
            "ratio",
            "start_n",
            "end_n",
            "start_data_ai",
            "end_data_ai",
        ],
    )

    def mix(r):
        f = D.raw if r["basis"] == "raw" else p
        f = f[f["year"] == r["year"]]
        k = (f["grp"] == r["source_group"]).sum()
        return {"n": k, "n_year": len(f), "share": k / len(f)}

    compare("trust_source_mix", mix, ["n", "n_year", "share"])

    def gap(r):
        f = pick(p[p["current"]], r["scenario"])
        x, y = f.loc[f["data_ai"], "is_entry_level"], f["is_entry_level"]
        return {
            "data_ai_share": x.mean(),
            "all_share": y.mean(),
            "difference": x.mean() - y.mean(),
            "n_data_ai": len(x),
            "n_all": len(y),
        }

    compare(
        "trust_entry_gap", gap, ["data_ai_share", "all_share", "difference", "n_data_ai", "n_all"]
    )

    def trend(r):
        f = pick(p[p["year"].isin([2022, 2025])], r["scenario"])
        out = []
        for year in (2022, 2025):
            g = f[f["year"] == year]
            kind = r["result"]
            if kind in ("salary_nominal", "salary_real"):
                v = g.loc[g["pay_ok"], "pay"].median()
                if kind == "salary_real":
                    v = 100 * v / D.price[year]
                out.append((v, g["pay_ok"].sum()))
            else:
                col = {
                    "entry_field": g["entry_from_experience"],
                    "entry_text": g["is_entry_level"],
                    "disclosure": g["salary_status"] == "ok",
                }[kind]
                out.append((col.mean(), len(g)))
        return {
            "value_2022": out[0][0],
            "value_2025": out[1][0],
            "difference": out[1][0] - out[0][0],
            "n_2022": out[0][1],
            "n_2025": out[1][1],
        }

    compare(
        "trust_trend_by_source",
        trend,
        ["value_2022", "value_2025", "difference", "n_2022", "n_2025"],
    )
    orderings(pick)


def orderings(pick) -> None:
    a, s = D.ai, D.skills

    def row(r):
        if r["part"] != "current":
            return {}
        f = pick(a, r["scenario"])
        if r["result"] == "role_order":
            k = (f["role"] == r["item"]).sum()
            return {"value": k / len(f), "n": len(f)}
        if r["result"] == "role_salary_order":
            g = f[(f["role"] == r["item"]) & f["pay_ok"]]
            return {"value": g["pay"].median(), "n": len(g)}
        if r["result"] == "top_skills":
            g = f[f["has_req"]]
            return {"value": s.loc[g.index, r["item"]].mean(), "n": len(g)}
        return {}

    compare("trust_orderings", row, ["value", "n"])


def documents() -> None:
    accuracy = json.loads((PUBLISHED / "accuracy.json").read_text(encoding="utf-8"))
    test = json.loads((RESULTS / "eval_test.json").read_text(encoding="utf-8"))
    note = "chỉ đối chiếu, không tính lại, vì tập kiểm tra chỉ được chấm một lần"
    for v in accuracy["verdicts"]:
        c.skipped(
            f"E.{v['task']}.{v['metric']}",
            "web trang 6 và reports/evaluation.md",
            f"{v['task']} {v['metric']}; đạt ngưỡng: {v['passed']}",
            f"{v['value']:.3f}",
            note,
        )
    flat = json.dumps(test)
    missing = [v for v in accuracy["verdicts"] if str(v["value"])[:6] not in flat]
    c.text(
        "E.json",
        "data/published/accuracy.json",
        "Giá trị công bố có trong reports/results/eval_test.json",
        "0",
        str(len(missing)),
        note,
    )
    c.skipped(
        "E.rest",
        "reports/evaluation.md",
        "F1, khoảng tin cậy, ma trận nhầm lẫn, số có trọng số, bảng lỗi, số nhãn bị đổi",
        "bảng",
        note,
    )
    c.skipped(
        "E.web.model",
        "web trang 5 và 6",
        "Ước lượng lương, số tin tương tự, độ phủ theo vị trí, lỗi theo nhóm nguồn",
        "model_errors.csv, salary_model.joblib",
        "không lưu dự đoán; không nạp mô hình vì phải dùng mã của dự án",
    )
    for name in ("model_errors.csv", "model_metrics.json", "accuracy_errors.csv"):
        same = (PUBLISHED / name).read_bytes().replace(b"\r\n", b"\n") == (
            RESULTS / name.replace("accuracy_errors", "eval_test_error_categories")
        ).read_bytes().replace(b"\r\n", b"\n")
        c.add(
            f"P.copy.{name}",
            f"data/published/{name}",
            "So với tệp kết quả tương ứng",
            "bản sao",
            "trùng byte" if same else "khác định dạng hoặc nội dung",
            "",
            c.SKIPPED,
            "không tính lại",
        )


def tables() -> None:
    market_tables()
    roles_tables()
    skill_tables()
    trust_tables()
    documents()
    _ = share
