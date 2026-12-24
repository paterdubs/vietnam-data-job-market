"""VietJobs benchmark: how much do the scores change when only the train/test split changes?

Run with ``uv run python -m analysis.d_vietjobs_benchmark`` (set ``OMP_NUM_THREADS=2``).

Fixed before any result was seen (the same text is stored in ``d_plan.json``):

- target: midpoint of the two-sided salary range, million VND per month;
- filter: both ends stated, low <= high <= 200; a run without the upper cut is a sensitivity check;
- features: word 1-2 grams of title, description and requirements, without any token holding a
  digit or a currency word, plus experience and category;
- models: train median; Ridge and distance-weighted 5 nearest neighbours, both on log salary;
- splits: random rows; random rows after removing copies; exact copies kept together; rows sharing
  a normalised description or requirements kept together;
- 10 seeded splits, 20% test; RMSE, MAE and R2 in million VND.

No title, text or vocabulary is printed or stored.
"""

import argparse
import csv
import json
import sys
import unicodedata
from collections.abc import Sequence
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.linear_model import Ridge
from sklearn.preprocessing import normalize

from analysis.common import write_csv, write_json
from vnjobs import config, ingest
from vnjobs.salary_model import scoring
from vnjobs.salary_model.features import clean_title, states_money
from vnjobs.salary_model.split import normalise_title

SEED = 20261224
SPLITS = 10
TEST_SHARE = 0.2
MAX_SALARY = 200
MIN_DF = 3
MAX_FEATURES = 20_000
RIDGE_ALPHA = 1.0
NEIGHBOURS = 5
# The most frequent terms are multiplied as dense arrays: same cosine, far less time and memory.
DENSE_TERMS = 1000
BATCH = 500
# Cosine distances below this are rounding noise of identical texts.
SAME_TEXT = 1e-6
TEXT_COLUMNS = ("job_title", "description", "requirements_text")

SCHEMES = ("random", "dedup_random", "exact_group", "content_group")
MODELS = ("median", "ridge", "knn")
METRICS = ("rmse", "mae", "r2")

# Best scores in Table 4 of arxiv.org/html/2603.05262, read on 2026-12-24.
PAPER = {"arxiv": "2603.05262", "best_rmse": 10.24, "best_r2": 0.23}

PLAN = {
    "target": "midpoint of salary_min and salary_max, million VND per month",
    "filter": f"both ends > 0, low <= high <= {MAX_SALARY}; sensitivity: no upper cut",
    "features": "TF-IDF word 1-2 grams of job_title, description, requirements_text with every "
    "token holding a digit and every currency word removed; one-hot experience and category",
    "vocabulary": f"train rows only, min_df {MIN_DF}, max {MAX_FEATURES} terms, sublinear tf",
    "models": f"train median; Ridge alpha {RIDGE_ALPHA} and {NEIGHBOURS}-NN (cosine, "
    "distance weighted), both on log salary",
    "splits": {
        "random": "rows at random, copies kept",
        "dedup_random": "first row of every (title, description, requirements) kept, then random",
        "exact_group": "rows with the same (title, description, requirements) on one side",
        "content_group": "rows sharing a normalised description or requirements on one side",
    },
    "repeats": f"{SPLITS} seeded splits from seed {SEED}, test share {TEST_SHARE}",
    "metrics": "RMSE, MAE, R2 in million VND; 95% intervals by bootstrap of content groups",
}

_QUERY = """
select
    coalesce(job_title, '') as job_title,
    coalesce(description, '') as description,
    coalesce(requirements_text, '') as requirements_text,
    coalesce(experience_required, '') as experience,
    coalesce(category, '') as category,
    try_cast(salary_min as double) as low,
    try_cast(salary_max as double) as high
from read_csv(?, header = true, delim = ',', quote = '"', escape = '"', all_varchar = true)
"""


def load(path: Path) -> pd.DataFrame:
    """Every row of the file, in file order, after checking the two control numbers."""
    ingest.check_vietjobs(path, config.VIETJOBS_FILE, config.VIETJOBS_DUPLICATE_ROWS)
    limits = {"memory_limit": "1GB", "threads": 2}
    with duckdb.connect(config=limits) as connection:
        return connection.execute(_QUERY, [str(path)]).df()


def filter_salaries(frame: pd.DataFrame, cap: float | None) -> tuple[pd.DataFrame, dict]:
    """Rows with a usable target, and how many rows each rule removed (rules in order)."""
    low, high = frame["low"].fillna(0), frame["high"].fillna(0)
    rules = {
        "not_stated": (low <= 0) & (high <= 0),
        "one_sided": (low <= 0) | (high <= 0),
        "low_above_high": low > high,
    }
    if cap is not None:
        rules["above_cap"] = high > cap
    dropped, removed = pd.Series(False, index=frame.index), {}
    for name, rule in rules.items():
        removed[name] = int((rule & ~dropped).sum())
        dropped = dropped | rule
    kept = frame[~dropped]
    return kept.assign(salary=(kept["low"] + kept["high"]) / 2).reset_index(drop=True), removed


def exact_keys(frame: pd.DataFrame) -> np.ndarray:
    """One integer per distinct (title, description, requirements), after NFC."""
    columns = [frame[c].map(lambda t: unicodedata.normalize("NFC", t)) for c in TEXT_COLUMNS]
    return pd.factorize(pd.Series(list(zip(*columns, strict=True))))[0]


def components(keys: Sequence[Sequence]) -> np.ndarray:
    """Connected components of rows sharing a non-empty value in any of the key columns."""
    parent = list(range(len(keys[0])))

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for column in keys:
        first: dict = {}
        for index, value in enumerate(column):
            if value != "":
                parent[find(index)] = find(first.setdefault(value, index))
    return np.array([find(index) for index in range(len(parent))])


def content_groups(frame: pd.DataFrame, exact: np.ndarray) -> np.ndarray:
    """Exact copies, plus rows whose description or requirements differ only in form."""
    normalised = [
        [normalise_title(text) for text in frame[column]]
        for column in ("description", "requirements_text")
    ]
    return components([exact.tolist(), *normalised])


def split_mask(groups: np.ndarray, seed: int) -> np.ndarray:
    """True for test rows: whole groups, in seeded random order, up to the test share."""
    names, sizes = np.unique(groups, return_counts=True)
    order = np.random.default_rng(seed).permutation(len(names))
    reached = np.cumsum(sizes[order])
    count = int(np.searchsorted(reached, TEST_SHARE * len(groups))) + 1
    return np.isin(groups, names[order[:count]])


def seen_in_train(key: np.ndarray, test: np.ndarray) -> np.ndarray:
    """For every test row, whether a training row has the same key."""
    return np.isin(key[test], key[~test])


def document(row: tuple[str, ...], *, strip_numbers: bool) -> str:
    text = " . ".join(row)
    return clean_title(text) if strip_numbers else unicodedata.normalize("NFC", text).lower()


def counts(frame: pd.DataFrame, *, strip_numbers: bool) -> sparse.csr_matrix:
    """Term counts of every row. Tokenising learns nothing; the vocabulary is chosen later.

    Terms in fewer than ``MIN_DF`` rows overall can never reach ``MIN_DF`` training rows, so
    dropping them here saves memory without telling the model anything about the test rows.
    """
    rows = zip(*(frame[column] for column in TEXT_COLUMNS), strict=True)
    documents = (document(row, strip_numbers=strip_numbers) for row in rows)
    vectorizer = CountVectorizer(ngram_range=(1, 2), min_df=MIN_DF, dtype=np.int32)
    return vectorizer.fit_transform(documents).tocsr()


def one_hot(frame: pd.DataFrame) -> sparse.csr_matrix:
    table = pd.get_dummies(frame[["experience", "category"]], dtype=np.float64)
    return sparse.csr_matrix(table.to_numpy())


def features(matrix: sparse.csr_matrix, table: sparse.csr_matrix, test: np.ndarray) -> tuple:
    """(train, test) matrices with vocabulary and IDF learned from the training rows only."""
    train_counts = matrix[~test]
    frequency = np.bincount(train_counts.indices, minlength=matrix.shape[1])
    eligible = np.flatnonzero(frequency >= MIN_DF)
    totals = np.asarray(train_counts.sum(axis=0)).ravel()[eligible]
    columns = np.sort(eligible[np.argsort(-totals, kind="stable")[:MAX_FEATURES]])
    weigher = TfidfTransformer(sublinear_tf=True)
    words_train = weigher.fit_transform(train_counts[:, columns])
    words_test = weigher.transform(matrix[test][:, columns])
    return (
        sparse.hstack([words_train, table[~test]], format="csr"),
        sparse.hstack([words_test, table[test]], format="csr"),
    )


def neighbour_mean(train, test, target: np.ndarray) -> np.ndarray:
    """Cosine nearest neighbours, weighted by 1 / distance; identical rows alone when present."""
    train = normalize(train).astype(np.float32).tocsc()
    test = normalize(test).astype(np.float32).tocsc()
    order = np.argsort(-np.diff(train.indptr), kind="stable")
    dense, rest = order[:DENSE_TERMS], order[DENSE_TERMS:]
    train_dense = np.ascontiguousarray(train[:, dense].toarray())
    test_dense = test[:, dense].tocsr()
    train_rest, test_rest = train[:, rest].T.tocsr(), test[:, rest].tocsr()
    predicted = np.empty(test.shape[0])
    for start in range(0, test.shape[0], BATCH):
        part = slice(start, start + BATCH)
        similarity = test_dense[part].toarray() @ train_dense.T
        similarity += (test_rest[part] @ train_rest).toarray()
        nearest = np.argpartition(-similarity, NEIGHBOURS - 1, axis=1)[:, :NEIGHBOURS]
        distance = 1.0 - np.take_along_axis(similarity, nearest, axis=1).astype(np.float64)
        same = distance < SAME_TEXT
        with np.errstate(divide="ignore"):
            weight = np.where(same.any(axis=1, keepdims=True), same, 1.0 / distance)
        predicted[part] = (weight * target[nearest]).sum(axis=1) / weight.sum(axis=1)
    return predicted


def predict(model: str, train, test, salary: np.ndarray) -> np.ndarray:
    """Predictions in million VND for the test rows."""
    if model == "median":
        return np.full(test.shape[0], np.median(salary))
    if model == "knn":
        return np.exp(neighbour_mean(train, test, np.log(salary)))
    return np.exp(Ridge(alpha=RIDGE_ALPHA).fit(train, np.log(salary)).predict(test))


def metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    squared = (actual - predicted) ** 2
    spread = np.sum((actual - actual.mean()) ** 2)
    return {
        "rmse": float(np.sqrt(squared.mean())),
        "mae": scoring.mae(actual, predicted),
        "r2": float(1 - squared.sum() / spread),
    }


class Errors:
    """Per-row absolute and squared errors, averaged over the splits that tested the row."""

    def __init__(self, rows: int) -> None:
        self.absolute = np.zeros(rows)
        self.squared = np.zeros(rows)
        self.times = np.zeros(rows)

    def add(self, positions: np.ndarray, error: np.ndarray) -> None:
        self.absolute[positions] += np.abs(error)
        self.squared[positions] += error**2
        self.times[positions] += 1


def paired_difference(first: Errors, second: Errors, rows: np.ndarray, groups) -> dict:
    """MAE and RMSE of ``first`` minus ``second`` on rows both have tested."""
    both = rows & (first.times > 0) & (second.times > 0)
    values = np.stack(
        [
            first.absolute[both] / first.times[both],
            second.absolute[both] / second.times[both],
            first.squared[both] / first.times[both],
            second.squared[both] / second.times[both],
        ],
        axis=1,
    )
    means = scoring.bootstrap_means(values, groups[both])
    point = values.mean(axis=0)
    result = {"n": int(both.sum())}
    for name, estimate, sample in (
        ("mae", point[0] - point[1], means[:, 0] - means[:, 1]),
        (
            "rmse",
            np.sqrt(point[2]) - np.sqrt(point[3]),
            np.sqrt(means[:, 2]) - np.sqrt(means[:, 3]),
        ),
    ):
        low, high = scoring.interval_95(sample)
        result[name] = {"difference": float(estimate), "low": low, "high": high}
    return result


def copy_gap(absolute: np.ndarray, copied: np.ndarray, groups: np.ndarray) -> dict:
    """MAE of test rows with and without a copy in train, with a group bootstrap interval."""
    flag = copied.astype(float)
    values = np.stack([absolute * flag, flag, absolute * (1 - flag), 1 - flag], axis=1)
    means = scoring.bootstrap_means(values, groups)
    gap = means[:, 0] / means[:, 1] - means[:, 2] / means[:, 3]
    low, high = scoring.interval_95(gap)
    with_copy, without = absolute[copied].mean(), absolute[~copied].mean()
    return {
        "n_with_copy": int(copied.sum()),
        "n_without_copy": int((~copied).sum()),
        "mae_with_copy": float(with_copy),
        "mae_without_copy": float(without),
        "difference": float(with_copy - without),
        "low": low,
        "high": high,
    }


class Sample:
    """The filtered rows with their duplicate keys, groups and features."""

    def __init__(self, frame: pd.DataFrame, *, strip_numbers: bool) -> None:
        self.salary = frame["salary"].to_numpy()
        self.exact = exact_keys(frame)
        self.content = content_groups(frame, self.exact)
        self.first = ~pd.Series(self.exact).duplicated().to_numpy()
        self.matrix = counts(frame, strip_numbers=strip_numbers)
        self.table = one_hot(frame)

    def split(self, scheme: str, seed: int) -> tuple[np.ndarray, np.ndarray]:
        """(rows used, test mask over those rows)."""
        used = np.flatnonzero(self.first) if scheme == "dedup_random" else None
        used = np.arange(len(self.salary)) if used is None else used
        groups = {"exact_group": self.exact, "content_group": self.content}.get(scheme)
        return used, split_mask(used if groups is None else groups[used], seed)


def evaluate(sample: Sample, scheme: str, seed: int, models: Sequence[str]) -> dict:
    """One split: the test positions, their actual salaries and each model's predictions."""
    used, test = sample.split(scheme, seed)
    train, held = features(sample.matrix[used], sample.table[used], test)
    salary = sample.salary[used]
    keys = {"exact": sample.exact[used], "content": sample.content[used]}
    return {
        "positions": used[test],
        "actual": salary[test],
        "n_train": int((~test).sum()),
        "copied": {name: seen_in_train(key, test) for name, key in keys.items()},
        "predicted": {m: predict(m, train, held, salary[~test]) for m in models},
    }


def run_splits(sample: Sample, variant: str, schemes, models) -> tuple[list, dict, dict]:
    """Scores of every split, per-row errors and the pooled rows of the random split."""
    scores, errors, pooled = [], {}, {}
    for scheme in schemes:
        for repeat in range(SPLITS):
            result = evaluate(sample, scheme, SEED + repeat, models)
            actual = result["actual"]
            for model, predicted in result["predicted"].items():
                scores.append(
                    {
                        "variant": variant,
                        "scheme": scheme,
                        "model": model,
                        "seed": SEED + repeat,
                        "n_train": result["n_train"],
                        "n_test": len(actual),
                        "exact_copy_share": float(result["copied"]["exact"].mean()),
                        "content_copy_share": float(result["copied"]["content"].mean()),
                        **metrics(actual, predicted),
                    }
                )
                row_errors = errors.setdefault((scheme, model), Errors(len(sample.salary)))
                row_errors.add(result["positions"], actual - predicted)
                if scheme == "random":
                    pooled.setdefault(model, []).append(
                        (
                            np.abs(actual - predicted),
                            result["copied"]["exact"],
                            sample.content[result["positions"]],
                        )
                    )
            print(f"{variant} {scheme} {repeat + 1}/{SPLITS}", file=sys.stderr, flush=True)
    return scores, errors, pooled


def summarise(scores: list[dict]) -> list[dict]:
    """Mean and range over the splits of every variant, scheme and model."""
    frame = pd.DataFrame(scores)
    rows = []
    for (variant, scheme, model), part in frame.groupby(["variant", "scheme", "model"], sort=False):
        row = {"variant": variant, "scheme": scheme, "model": model, "splits": len(part)}
        for column in ("n_train", "n_test", "exact_copy_share", "content_copy_share"):
            row[column] = float(part[column].mean())
        for metric in METRICS:
            row[f"{metric}_mean"] = float(part[metric].mean())
            row[f"{metric}_min"] = float(part[metric].min())
            row[f"{metric}_max"] = float(part[metric].max())
        rows.append(row)
    return rows


def seed_differences(scores: list[dict]) -> list[dict]:
    """Each scheme minus the random split, paired by seed."""
    frame = pd.DataFrame(scores).set_index(["variant", "model", "seed", "scheme"])
    rows = []
    for (variant, model), part in frame.groupby(level=["variant", "model"], sort=False):
        wide = part[list(METRICS)].droplevel(["variant", "model"]).unstack("scheme")
        for scheme in SCHEMES[1:]:
            if scheme not in wide[METRICS[0]]:
                continue
            row = {"variant": variant, "model": model, "scheme": scheme, "splits": len(wide)}
            for metric in METRICS:
                gap = wide[metric][scheme] - wide[metric]["random"]
                row[f"{metric}_mean"] = float(gap.mean())
                row[f"{metric}_min"] = float(gap.min())
                row[f"{metric}_max"] = float(gap.max())
            rows.append(row)
    return rows


def describe(raw: pd.DataFrame, frame: pd.DataFrame, removed: dict, sample: Sample) -> dict:
    """Counts of the file, the filter and the copies among the modelling rows."""
    table = pd.DataFrame(
        {"key": sample.exact, "low": frame["low"], "high": frame["high"]}
    ).drop_duplicates()
    ranges = table.groupby("key").size()
    sizes = np.bincount(sample.exact)
    content_sizes = np.unique(sample.content, return_counts=True)[1]
    texts = zip(*(frame[column] for column in TEXT_COLUMNS), strict=True)
    quantiles = np.quantile(sample.salary, [0.5, 0.95])
    return {
        "raw_rows": len(raw),
        "raw_duplicate_rows": config.VIETJOBS_DUPLICATE_ROWS,
        "removed": removed,
        "rows": len(frame),
        "salary_median": float(quantiles[0]),
        "salary_p95": float(quantiles[1]),
        "distinct_rows": int(sample.first.sum()),
        "duplicate_rows": int((~sample.first).sum()),
        "rows_with_a_copy": int(sizes[sizes > 1].sum()),
        "rows_with_a_copy_and_other_salary": int(sizes[ranges.index[ranges > 1]].sum()),
        "content_groups": len(content_sizes),
        "largest_content_group": int(content_sizes.max()),
        "rows_quoting_money": int(sum(states_money(" . ".join(t)) for t in texts)),
    }


def analyse(raw: pd.DataFrame) -> tuple[dict, list[dict], list[dict], list[dict]]:
    """All numbers of the study: summary, per-split scores, their means and differences."""
    frame, removed = filter_salaries(raw, MAX_SALARY)
    sample = Sample(frame, strip_numbers=True)
    data = describe(raw, frame, removed, sample)
    scores, errors, pooled = run_splits(sample, "main", SCHEMES, MODELS)

    has_copy = np.bincount(sample.exact)[sample.exact] > 1
    paired, gaps = {}, {}
    for model in MODELS:
        random = errors[("random", model)]
        for scheme in ("exact_group", "content_group"):
            for subset, rows in (
                ("all", np.ones(len(frame), bool)),
                ("with_copy", has_copy),
                ("without_copy", ~has_copy),
            ):
                paired[f"{model}/{scheme}/{subset}"] = paired_difference(
                    random, errors[(scheme, model)], rows, sample.content
                )
        gaps[model] = copy_gap(*(np.concatenate(part) for part in zip(*pooled[model], strict=True)))
    del sample, errors, pooled

    raw_text = Sample(frame, strip_numbers=False)
    extra, _, _ = run_splits(
        raw_text, "numbers_kept", ("random", "content_group"), ("ridge", "knn")
    )
    del raw_text

    wide_frame, wide_removed = filter_salaries(raw, None)
    wide = Sample(wide_frame, strip_numbers=True)
    uncapped, _, _ = run_splits(wide, "no_cap", ("random", "content_group"), ("median", "ridge"))
    scores = scores + extra + uncapped
    data["rows_no_cap"] = len(wide_frame)
    data["removed_no_cap"] = wide_removed

    summary = {"data": data, "paired": paired, "copy_gap": gaps, "paper": PAPER}
    return summary, scores, summarise(scores), seed_differences(scores)


def _number(value: float, digits: int = 2) -> str:
    text = f"{value:,.{digits}f}"
    return text.translate(str.maketrans(",.", ".,"))


def _count(value: float) -> str:
    return _number(value, 0)


def _percent(value: float) -> str:
    return _number(100 * value, 1) + "%"


def _signed(value: float) -> str:
    return ("+" if value > 0 else "") + _number(value)


def _interval(item: dict) -> str:
    return f"{_signed(item['difference'])} ({_signed(item['low'])} đến {_signed(item['high'])})"


SCHEME_NAMES = {
    "random": "(a)",
    "dedup_random": "(b)",
    "exact_group": "(c)",
    "content_group": "(d)",
}
MODEL_NAMES = {"median": "Trung vị", "ridge": "Ridge", "knn": "5 láng giềng"}


def render(summary: dict, means: list[dict], differences: list[dict]) -> str:
    """The report in Vietnamese; every number in it comes from the three arguments."""
    by_key = {(r["variant"], r["scheme"], r["model"]): r for r in means}
    gap_by_key = {(r["variant"], r["model"], r["scheme"]): r for r in differences}
    data, paired, paper = summary["data"], summary["paired"], summary["paper"]

    def cell(variant, scheme, model, metric):
        return float(by_key[(variant, scheme, model)][f"{metric}_mean"])

    def score_row(scheme, model):
        row = by_key[("main", scheme, model)]
        spread = f"{_number(row['rmse_min'])}–{_number(row['rmse_max'])}"
        return (
            f"| {SCHEME_NAMES[scheme]} | {MODEL_NAMES[model]} | {_number(row['rmse_mean'])} "
            f"({spread}) | {_number(row['mae_mean'])} | {_number(row['r2_mean'], 3)} |"
        )

    ridge = paired["ridge/content_group/all"]
    knn = paired["knn/content_group/all"]
    lines = [
        "# VietJobs: cách chia train/test đổi chỉ số bao nhiêu",
        "",
        "## Trả lời",
        "",
        "Với cùng dữ liệu và phương pháp, chia ngẫu nhiên từng dòng cho chỉ số đẹp hơn chia "
        "theo nhóm nội dung:",
        "",
    ]
    for model in ("ridge", "knn"):
        first = ("main", "random", model)
        last = ("main", "content_group", model)
        lines.append(
            f"- **{MODEL_NAMES[model]}:** MAE {_number(cell(*first, 'mae'))} so với "
            f"{_number(cell(*last, 'mae'))} triệu; RMSE {_number(cell(*first, 'rmse'))} so với "
            f"{_number(cell(*last, 'rmse'))}; R² {_number(cell(*first, 'r2'), 3)} so với "
            f"{_number(cell(*last, 'r2'), 3)}."
        )
    exact = gap_by_key[("main", "ridge", "exact_group")]["mae_mean"]
    total = gap_by_key[("main", "ridge", "content_group")]["mae_mean"]
    lines += [
        "",
        f"Trong mức chênh {_number(total)} triệu MAE của Ridge, {_number(exact)} mất đi khi chỉ "
        "giữ các bản sao y hệt ở cùng một phía; phần còn lại mất thêm khi giữ cả tin gần giống. "
        "Đây là lợi thế do train chứa nội dung của dòng kiểm tra, không phải do mô hình giỏi "
        "hơn. Người dùng bộ dữ liệu này nên gom nhóm các tin trùng và gần giống trước khi chia.",
        "",
        "## Dữ liệu và cách làm",
        "",
        f"- {_count(data['raw_rows'])} dòng, trong đó {_count(data['raw_duplicate_rows'])} dòng "
        "trùng theo tiêu đề, mô tả và yêu cầu.",
        "- Đích: trung điểm khoảng lương, triệu VND/tháng. Loại "
        f"{_count(data['removed']['not_stated'])} dòng không ghi lương, "
        f"{_count(data['removed']['one_sided'])} dòng chỉ ghi một đầu, "
        f"{_count(data['removed']['low_above_high'])} dòng ngược hai đầu, "
        f"{_count(data['removed']['above_cap'])} dòng quá {MAX_SALARY} triệu. Còn "
        f"{_count(data['rows'])} dòng (trung vị {_number(data['salary_median'])}), "
        f"{_count(data['duplicate_rows'])} dòng lặp lại dòng trước.",
        "- Đặc trưng: TF-IDF tiêu đề, mô tả, yêu cầu (xóa từ chứa chữ số và từ chỉ tiền), "
        "kinh nghiệm, ngành. Từ vựng chỉ học trên train.",
        f"- {SPLITS} lần chia với hạt giống cố định, {_percent(TEST_SHARE)} để kiểm tra. Không "
        "có cột công ty nên không nhóm theo công ty được.",
        "",
        "Bốn cách chia: **(a)** ngẫu nhiên từng dòng; **(b)** bỏ dòng trùng rồi chia ngẫu "
        "nhiên; **(c)** bản sao y hệt ở cùng một phía; **(d)** tin giống mô tả hoặc yêu cầu ở "
        "cùng một phía.",
        "",
        "## Kết quả",
        "",
        "Trung bình các lần chia; trong ngoặc là thấp nhất và cao nhất (không phải khoảng tin "
        "cậy).",
        "",
        "| Chia | Mô hình | RMSE | MAE | R² |",
        "|---|---|---|---|---|",
        *[score_row(scheme, model) for scheme in SCHEMES for model in ("ridge", "knn")],
        "",
    ]
    median_mae = [cell("main", scheme, "median", "mae") for scheme in SCHEMES]
    median_rmse = [cell("main", scheme, "median", "rmse") for scheme in SCHEMES]
    lines += [
        f"Mốc trung vị: MAE {_number(min(median_mae))}–{_number(max(median_mae))}, RMSE "
        f"{_number(min(median_rmse))}–{_number(max(median_rmse))} ở cả bốn cách.",
        "",
        "| Chia | Dòng kiểm tra | Có bản sao y hệt trong train | Có tin gần giống trong train |",
        "|---|---|---|---|",
    ]
    for scheme in SCHEMES:
        row = by_key[("main", scheme, "ridge")]
        lines.append(
            f"| {SCHEME_NAMES[scheme]} | {_count(row['n_test'])} | "
            f"{_percent(row['exact_copy_share'])} | {_percent(row['content_copy_share'])} |"
        )
    dedup = gap_by_key[("main", "ridge", "dedup_random")]
    lines += [
        "",
        f"Cách (b) đổi MAE của Ridge so với (a) {_signed(dedup['mae_mean'])} (từ "
        f"{_signed(dedup['mae_min'])} đến {_signed(dedup['mae_max'])}, ghép theo hạt giống): "
        "bỏ dòng trùng y hệt chưa đủ, vì tin gần giống vẫn nằm ở hai phía.",
        "",
        "## Phép đo trên cùng các dòng",
        "",
        "Tập kiểm tra mỗi cách chia có cơ cấu khác nhau, (b) còn bỏ bớt dòng. (a), (c), (d) "
        "dùng cùng bộ dòng nên so được từng dòng. Số âm nghĩa là (a) sai ít hơn; "
        "trong ngoặc là khoảng 95% "
        "lấy bootstrap theo nhóm nội dung.",
        "",
        f"- MAE (a) trừ (d), n = {_count(ridge['n'])} dòng được kiểm tra ở cả hai: Ridge "
        f"{_interval(ridge['mae'])}; láng giềng {_interval(knn['mae'])}.",
        f"- RMSE (a) trừ (d): Ridge {_interval(ridge['rmse'])}; láng giềng "
        f"{_interval(knn['rmse'])}.",
    ]
    for subset, label in (("with_copy", "có"), ("without_copy", "không có")):
        first = paired[f"ridge/exact_group/{subset}"]
        second = paired[f"knn/exact_group/{subset}"]
        lines.append(
            f"- MAE (a) trừ (c), dòng {label} bản sao y hệt (n = {_count(first['n'])}): Ridge "
            f"{_interval(first['mae'])}; láng giềng {_interval(second['mae'])}."
        )
    gaps = summary["copy_gap"]
    lines += [
        "",
        "Trong tập kiểm tra của (a), MAE của dòng có bản sao trong train trừ dòng không có "
        f"(gộp các lần chia: {_count(gaps['ridge']['n_with_copy'])} và "
        f"{_count(gaps['ridge']['n_without_copy'])} lượt): "
        + "; ".join(f"{MODEL_NAMES[m]} {_interval(gaps[m])}" for m in MODELS)
        + ". Trung vị không nhớ gì: số của nó là khác biệt sẵn có giữa hai nhóm dòng.",
        "",
        f"Trong {_count(data['rows_with_a_copy'])} dòng có bản sao, "
        f"{_count(data['rows_with_a_copy_and_other_salary'])} "
        f"({_percent(data['rows_with_a_copy_and_other_salary'] / data['rows_with_a_copy'])}) "
        "thuộc nhóm ghi lương không giống nhau.",
        "",
        "## Số tiền trong nội dung tin",
        "",
    ]
    changes = [
        cell("numbers_kept", scheme, model, metric) - cell("main", scheme, model, metric)
        for scheme in ("random", "content_group")
        for model in ("ridge", "knn")
        for metric in ("mae", "rmse")
    ]
    lines += [
        f"{_count(data['rows_quoting_money'])} dòng "
        f"({_percent(data['rows_quoting_money'] / data['rows'])}) có vẻ ghi sẵn số tiền. Đây là "
        "một đường rò rỉ khác. Giữ lại chữ số và từ chỉ tiền (gồm cả số không phải tiền) chỉ "
        f"đổi MAE và RMSE trung bình từ {_signed(min(changes))} đến {_signed(max(changes))} "
        "triệu (Ridge và láng giềng, cách (a) và (d)): trên toàn tập, ảnh hưởng rất nhỏ.",
        "",
        "## Vì sao không so trực tiếp với bài báo VietJobs",
        "",
        f"Bài báo (arXiv {paper['arxiv']}, bản HTML đọc ngày 24/12/2026) có RMSE tốt nhất "
        f"{_number(paper['best_rmse'])} và R² {_number(paper['best_r2'])} (Bảng 4): mô hình "
        "Llama-SEA-LION-v3-8B-IT tinh chỉnh trên cả hai bộ dữ liệu, chấm trên VietJobs. "
        "Không so trực tiếp được, vì:",
        "",
        "- Họ dùng mô hình ngôn ngữ lớn; ở đây là mô hình tuyến tính và láng giềng.",
        "- Tập kiểm tra khác nhau. Bài báo ghi chia 80/10/10 (train/dev/test). Phần chúng tôi "
        "đọc không thấy nêu cách xử lý tin trùng khi chia; mục hạn chế của bài có nói nội dung "
        "tin đôi khi trùng hoặc theo mẫu.",
        "- Cách lọc và định nghĩa lương có thể khác. RMSE và R² nhạy với lương cực lớn: bỏ "
        f"ngưỡng {MAX_SALARY} triệu ({_count(data['rows_no_cap'])} dòng), Ridge có RMSE "
        f"{_number(cell('no_cap', 'random', 'ridge', 'rmse'))} ở (a) và "
        f"{_number(cell('no_cap', 'content_group', 'ridge', 'rmse'))} ở (d), R² "
        f"{_number(cell('no_cap', 'random', 'ridge', 'r2'), 3)} và "
        f"{_number(cell('no_cap', 'content_group', 'ridge', 'r2'), 3)}.",
        "- Chúng tôi không biết tin trùng nằm ở phía nào trong cách chia của họ, nên không kết "
        "luận gì về kết quả của họ.",
        "",
        "## Giới hạn",
        "",
        "- (d) chỉ bắt được mô tả hoặc yêu cầu giống nhau sau khi chuẩn hóa chữ hoa và dấu "
        "câu; tin viết lại vẫn có thể nằm ở hai phía.",
        "- Tham số mô hình đặt trước, không tinh chỉnh.",
        "",
        "Chạy lại: `uv run python -m analysis.d_vietjobs_benchmark`.",
        "",
    ]
    return "\n".join(lines)


def read_results(folder: Path) -> tuple[dict, list[dict], list[dict]]:
    """The saved summary, means and differences, numbers parsed back."""

    def table(name: str) -> list[dict]:
        with (folder / name).open(encoding="utf-8", newline="") as handle:
            text = ("variant", "scheme", "model")
            return [
                {k: v if k in text else float(v) for k, v in row.items()}
                for row in csv.DictReader(handle)
            ]

    summary = json.loads((folder / "d_summary.json").read_text(encoding="utf-8"))
    return summary, table("d_scores_summary.csv"), table("d_differences.csv")


def write_report(results: Path, report: Path) -> None:
    text = render(*read_results(results))
    report.write_text(text, encoding="utf-8", newline="\n")


def peak_memory_mb() -> float | None:
    """Peak working set of this process on Windows; None elsewhere."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in "abcdefgh"
        ]

    counters = Counters(cb=ctypes.sizeof(Counters))
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    ok = kernel.K32GetProcessMemoryInfo(
        kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    )
    # The first size field after the fault count is the peak working set.
    return counters.a / 1024**2 if ok else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--report-only", action="store_true", help="rebuild the report")
    results = config.RESULTS_DIR
    report = config.PROJECT_ROOT / "reports" / "vietjobs_benchmark.md"
    if not parser.parse_args().report_only:
        write_json(results / "d_plan.json", PLAN)
        raw = load(config.raw_dir() / config.VIETJOBS_FILE.filename)
        summary, scores, means, differences = analyse(raw)
        write_json(results / "d_summary.json", summary)
        write_csv(results / "d_scores_by_split.csv", scores)
        write_csv(results / "d_scores_summary.csv", means)
        write_csv(results / "d_differences.csv", differences)
    write_report(results, report)
    print(f"peak memory MB: {peak_memory_mb()}", file=sys.stderr)


if __name__ == "__main__":
    main()
