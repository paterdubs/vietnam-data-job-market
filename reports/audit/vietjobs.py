"""reports/vietjobs_benchmark.md, from data/raw/VietJobs.csv with our own code."""

from __future__ import annotations

import unicodedata
from functools import lru_cache

import checks as c
import numpy as np
import pandas as pd
from common import ROOT, SEED, D
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.preprocessing import OneHotEncoder

DOC = "reports/vietjobs_benchmark.md"
TEXT = ["job_title", "description", "requirements_text"]


@lru_cache(maxsize=1)
def load() -> pd.DataFrame:
    path = (ROOT / "data/raw/VietJobs.csv").as_posix()
    cols = ", ".join([*TEXT, "experience_required", "category", "salary_min", "salary_max"])
    f = D.con.sql(f"select {cols} from read_csv('{path}', header=true)").df()
    for col in TEXT:
        f[col] = f[col].fillna("")
    return f


def nfc(f: pd.DataFrame) -> pd.DataFrame:
    """Same text in one Unicode form, so composed and decomposed Vietnamese compare equal."""
    return f.assign(**{col: f[col].map(lambda v: unicodedata.normalize("NFC", v)) for col in TEXT})


def normalise(s: pd.Series) -> pd.Series:
    return s.str.lower().str.replace(r"[\W_]+", " ", regex=True).str.strip()


def content_groups(f: pd.DataFrame) -> np.ndarray:
    """Rows sharing a normalised description or requirements, transitively."""
    parent = np.arange(len(f))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for col in ("description", "requirements_text"):
        first: dict[str, int] = {}
        for i, v in enumerate(normalise(f[col])):
            if not v:
                continue
            j = first.setdefault(v, i)
            if j != i:
                parent[find(i)] = find(j)
    return np.array([find(i) for i in range(len(f))])


@lru_cache(maxsize=1)
def usable() -> pd.DataFrame:
    f = load()
    lo, hi = f["salary_min"].fillna(0), f["salary_max"].fillna(0)
    keep = (lo > 0) & (hi > 0) & (lo <= hi) & (hi <= 200)
    g = nfc(f[keep].reset_index(drop=True))
    g["target"] = (g["salary_min"] + g["salary_max"]) / 2
    g["exact"] = g.groupby(TEXT, sort=False).ngroup()
    g["content"] = content_groups(g)
    return g


def descriptive() -> None:
    f = load()
    c.num("V.rows", DOC, "Số dòng", "48.092", len(f))
    c.num(
        "V.dup",
        DOC,
        "Dòng trùng (tiêu đề, mô tả, yêu cầu)",
        "10.677",
        int(f.duplicated(TEXT).sum()),
    )
    c.num(
        "J17",
        "docs/SYSTEM_DESIGN.md §4 J17",
        "Dòng trùng (%)",
        "22",
        100 * f.duplicated(TEXT).mean(),
    )
    lo, hi = f["salary_min"].fillna(0), f["salary_max"].fillna(0)
    c.num("V.none", DOC, "Không ghi lương", "13.730", int(((lo <= 0) & (hi <= 0)).sum()))
    c.num("V.one", DOC, "Chỉ ghi một đầu", "47", int(((lo > 0) ^ (hi > 0)).sum()))
    c.num("V.rev", DOC, "Ngược hai đầu", "0", int(((lo > 0) & (hi > 0) & (lo > hi)).sum()))
    c.num("V.cap", DOC, "Quá 200 triệu", "26", int(((lo > 0) & (lo <= hi) & (hi > 200)).sum()))
    g = usable()
    c.num("V.left", DOC, "Số dòng còn lại", "34.289", len(g))
    c.num("V.median", DOC, "Trung vị đích", "13,00", g["target"].median())
    c.num(
        "V.left.dup",
        DOC,
        "Dòng lặp trong phần còn lại",
        "7.743",
        int(g.duplicated(TEXT).sum()),
        "khớp khi chuẩn hóa Unicode NFC trước khi so; so nguyên văn được 7.731",
    )
    got = g["content"].nunique()
    c.add(
        "V.groups",
        "reports/results/d_summary.json",
        "Số nhóm nội dung",
        "21.706",
        got,
        "±0",
        c.MATCH if got == 21706 else c.UNCLEAR,
        "cách chuẩn hóa chữ không được mô tả đủ",
    )
    for code, a, b in (("a", "34,1", "53,3"),):
        exact, near = [], []
        for seed in range(10):
            test = split(g, "random", SEED + seed)
            exact.append(g.loc[test, "exact"].isin(set(g.loc[~test, "exact"])).mean())
            near.append(g.loc[test, "content"].isin(set(g.loc[~test, "content"])).mean())
        for name, pub, got in (("exact", a, exact), ("near", b, near)):
            got = 100 * float(np.mean(got))
            c.add(
                f"V.{code}.{name}",
                DOC,
                f"Chia ngẫu nhiên: % dòng kiểm tra có bản sao ({name})",
                pub,
                round(got, 2),
                "±0,5",
                c.MATCH if abs(got - c.parse(pub)[0]) <= 0.5 else c.DIFF,
                "10 lần chia riêng",
            )


def split(g: pd.DataFrame, how: str, seed: int) -> np.ndarray:
    """Boolean test mask holding about 20% of rows."""
    rng = np.random.default_rng(seed)
    if how == "random":
        test = np.zeros(len(g), bool)
        test[rng.choice(len(g), round(0.2 * len(g)), replace=False)] = True
        return test
    key = g["exact" if how == "exact" else "content"].to_numpy()
    groups, counts = np.unique(key, return_counts=True)
    order = rng.permutation(len(groups))
    cut = np.searchsorted(np.cumsum(counts[order]), 0.2 * len(g)) + 1
    return np.isin(key, groups[order[:cut]])


def features(g: pd.DataFrame, test: np.ndarray):
    money = r"\S*\d\S*|\b(?:triệu|trieu|tr|vnd|vnđ|usd|đồng|lương|luong)\b"
    text = (
        (g[TEXT[0]] + " " + g[TEXT[1]] + " " + g[TEXT[2]])
        .str.lower()
        .str.replace(money, " ", regex=True)
    )
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=20000, sublinear_tf=True)
    hot = OneHotEncoder(handle_unknown="ignore")
    cats = g[["experience_required", "category"]].fillna("").astype(str)
    train = sparse.hstack([vec.fit_transform(text[~test]), hot.fit_transform(cats[~test])])
    held = sparse.hstack([vec.transform(text[test]), hot.transform(cats[test])])
    return train.tocsr(), held.tocsr()


def models(seeds: int = 2) -> None:
    g = usable()
    out = {}
    for how in ("random", "content"):
        rows = []
        for seed in range(seeds):
            test = split(g, how, SEED + seed)
            x, z = features(g, test)
            y = g["target"].to_numpy()
            pred = np.exp(Ridge(alpha=1.0).fit(x, np.log(y[~test])).predict(z))
            err = pred - y[test]
            med = np.median(y[~test]) - y[test]
            rows.append(
                (
                    np.abs(err).mean(),
                    np.sqrt((err**2).mean()),
                    1 - (err**2).sum() / ((y[test] - y[test].mean()) ** 2).sum(),
                    np.abs(med).mean(),
                )
            )
        out[how] = np.mean(rows, axis=0)
    note = f"mô hình Ridge tự viết, {seeds} lần chia; chỉ đòi cùng cỡ"
    for how, label, pubs in (
        ("random", "a", ("3,46", "7,11", "0,473")),
        ("content", "d", ("4,15", "8,06", "0,339")),
    ):
        for i, (name, pub, tol) in enumerate(
            zip(("MAE", "RMSE", "R2"), pubs, (0.25, 0.6, 0.06), strict=True)
        ):
            got = float(out[how][i])
            c.add(
                f"V.ridge.{label}.{name}",
                DOC,
                f"Ridge {name}, cách ({label})",
                pub,
                round(got, 3),
                f"±{tol}",
                c.MATCH if abs(got - c.parse(pub)[0]) <= tol else c.DIFF,
                note,
            )
    gap = float(out["content"][0] - out["random"][0])
    c.add(
        "V.ridge.gap",
        DOC,
        "Chênh MAE (d) − (a)",
        "0,69",
        round(gap, 3),
        "±0,2",
        c.MATCH if abs(gap - 0.69) <= 0.2 else c.DIFF,
        note,
    )
    for how in ("random", "content"):
        got = float(out[how][3])
        c.add(
            f"V.median_mae.{how}",
            DOC,
            "Mốc trung vị MAE (5,49–5,57)",
            "5,49–5,57",
            round(got, 3),
            "±0,08",
            c.MATCH if 5.41 <= got <= 5.65 else c.DIFF,
            note,
        )
    c.skipped(
        "V.knn_and_rest",
        DOC,
        "Hàng 5 láng giềng, cách (b), (c), khoảng ghép cặp, "
        "0,37; 0,23; 556 dòng ghi tiền; 2,7%; bỏ ngưỡng 200",
        "bảng",
        "không viết lại toàn bộ thí nghiệm; chỉ kiểm chiều và cỡ của chênh lệch (a)/(d)",
    )
