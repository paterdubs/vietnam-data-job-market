"""docs/MODEL_CARD.md: data counts, an independent retrain, and the reported test figures."""

from __future__ import annotations

import json

import checks as c
import numpy as np
import pandas as pd
from common import ENRICH, RESULTS, SEED, D, share
from sklearn.ensemble import HistGradientBoostingRegressor

DOC = "docs/MODEL_CARD.md"


def tech() -> pd.DataFrame:
    p = D.p
    return p[p["is_tech"].astype(bool) & p["pay_ok"]].reset_index(drop=True)


def linked_groups(f: pd.DataFrame) -> np.ndarray:
    """Postings sharing a company or a description, transitively."""
    parent = np.arange(len(f))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for col in ("cid", "desc_hash"):
        first: dict = {}
        for i, v in enumerate(f[col]):
            j = first.setdefault(v, i)
            if j != i:
                parent[find(i)] = find(j)
    return np.array([find(i) for i in range(len(f))])


def counts() -> None:
    f = tech()
    c.num("M.n", DOC, "Tin công nghệ có lương", "8.452", len(f))
    c.num("M.ai", DOC, "Trong đó Data/AI", "753", int(f["data_ai"].sum()))
    c.num("M.ai.cur", DOC, "Data/AI 2025–2026", "503", int((f["data_ai"] & f["current"]).sum()))
    g = linked_groups(f)
    c.num("M.groups", DOC, "Số nhóm (chung công ty hoặc mô tả)", "4.338", len(np.unique(g)))
    c.num("M.largest", DOC, "Nhóm lớn nhất", "154", int(pd.Series(g).value_counts().iloc[0]))
    plain = f["title"].str.replace(r"[\W_]+", " ", regex=True).str.strip()
    keyed = (
        f.assign(g=g, t=plain).groupby(["t", "salary_min", "salary_max"])["g"].transform("nunique")
    )
    c.num(
        "M.near",
        DOC,
        "Tin có bản cùng tiêu đề và lương ở nhóm khác",
        "1.439",
        int((keyed > 1).sum()),
    )
    c.nums("M.split", DOC, "Kiểm tra + phần còn lại = tổng", ["8.452"], [1691 + 6761])
    raw = D.raw
    c.num(
        "M.disc.C",
        DOC,
        "Nhóm C công khai lương (%)",
        "58",
        share(raw.loc[raw["grp"] == "C", "salary"].fillna("").str.contains(r"[1-9]")),
    )
    c.skipped(
        "M.titles",
        DOC,
        "366 tiêu đề (4,3%) có vẻ ghi sẵn lương",
        "366; 4,3%",
        "tiêu chí 'có vẻ ghi lương' không được định nghĩa trong tài liệu",
    )


def own_model(seeds: int = 5) -> None:
    f = tech()
    groups = linked_groups(f)
    skill = D.con.sql(f"select id, skill from '{ENRICH}/posting_skill.parquet'").df()
    skill = skill[skill["id"].isin(f["id"])]
    skills = pd.crosstab(skill["id"], skill["skill"]).reindex(f["id"], fill_value=0)
    pv = D.prov[D.prov["id"].isin(f["id"])]
    prov = pd.crosstab(pv["id"], pv["province"]).reindex(f["id"], fill_value=0)
    x = np.column_stack(
        [
            pd.get_dummies(f["role"]).to_numpy(float),
            pd.get_dummies(f["band"]).to_numpy(float),
            skills.to_numpy(float),
            prov.to_numpy(float),
        ]
    )
    y = f["pay"].to_numpy()
    near = f.groupby(["title", "salary_min", "salary_max"]).ngroup().to_numpy()
    out = []
    for seed in range(seeds):
        rng = np.random.default_rng(SEED + seed)
        ids, sizes = np.unique(groups, return_counts=True)
        order = rng.permutation(len(ids))
        cut = np.searchsorted(np.cumsum(sizes[order]), 0.2 * len(f)) + 1
        test = np.isin(groups, ids[order[:cut]])
        train = ~test & ~np.isin(near, near[test])
        model = HistGradientBoostingRegressor(
            loss="quantile",
            quantile=0.5,
            max_leaf_nodes=15,
            learning_rate=0.05,
            max_iter=300,
            random_state=0,
        )
        pred = np.exp(model.fit(x[train], np.log(y[train])).predict(x[test]))
        tr, te = f[train], f[test]
        cell = tr.groupby(["role", "band"])["pay"].agg(["median", "size"])
        cell = cell.loc[cell["size"] >= 20, "median"]
        band = tr.groupby("band")["pay"].median()
        base = np.array(
            [
                cell.get((r, b), band.get(b, tr["pay"].median()))
                for r, b in zip(te["role"], te["band"], strict=True)
            ]
        )
        mae, mb = np.abs(pred - y[test]).mean(), np.abs(base - y[test]).mean()
        out.append((mae, mb, 100 * (1 - mae / mb), np.abs(tr["pay"].median() - y[test]).mean()))
    lo, hi = np.min(out, axis=0), np.max(out, axis=0)
    for code, i, pub, desc in (
        ("mae", 0, "6,02", "MAE bản biểu mẫu"),
        ("base", 1, "6,88", "MAE mốc vị trí × kinh nghiệm"),
        ("impr", 2, "12,4", "Mức giảm MAE (%)"),
        ("overall", 3, "7,58", "MAE mốc trung vị chung"),
    ):
        # A different test set cannot confirm or refute the figure: report the range only.
        c.skipped(
            f"M.own.{code}",
            DOC,
            desc,
            pub,
            f"khác tập kiểm tra; huấn luyện lại bằng mã riêng, 5 cách chia: "
            f"{lo[i]:.2f} đến {hi[i]:.2f}",
        )


def reported() -> None:
    doc = json.loads((RESULTS / "model_metrics.json").read_text(encoding="utf-8"))
    test = doc["test"]["all_tech"]
    pubs = (
        ("form.mae", "6,02", test["form"]["mae"]),
        ("form.cov", "80,5", 100 * test["form"]["coverage"]),
        ("form.w25", "49,3", 100 * test["form"]["within_25pct"]),
        ("form.width", "17,0", test["form"]["median_width"]),
        ("form.impr", "12,4", 100 * test["form"]["mae_improvement"]),
        ("full.mae", "4,99", test["full"]["mae"]),
        ("full.cov", "81,9", 100 * test["full"]["coverage"]),
    )
    for code, pub, value in pubs:
        c.skipped(
            f"M.rep.{code}",
            DOC,
            f"Chỉ số tập kiểm tra {code} (khớp model_metrics.json: "
            f"{abs(value - c.parse(pub)[0]) < 0.06})",
            pub,
            "không lưu dự đoán hay cách chia; chỉ đối chiếu với model_metrics.json",
        )
    c.skipped(
        "M.rest",
        DOC,
        "Bảng kiểm định chéo, lỗi theo nhóm, độ nhạy, tập con Data/AI",
        "bảng",
        "không lưu dự đoán; không tính lại",
    )
    cov = test["form"]["mae_improvement_ci95"]
    c.nums(
        "M.gate.ci",
        DOC,
        "Khoảng mức giảm MAE (đối chiếu JSON)",
        ["8,6", "16,3"],
        [100 * cov[0], 100 * cov[1]],
        "chỉ đối chiếu với model_metrics.json",
    )
    c.ROWS[-2]["ket_luan"] = c.ROWS[-1]["ket_luan"] = c.SKIPPED
