"""Helpers shared by the analysis scripts. Run a script as ``python -m analysis.<name>``."""

import csv
import json
from collections.abc import Iterator, Sequence
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from vnjobs import config
from vnjobs.evaluate.metrics import wilson

__all__ = [
    "bootstrap_weights",
    "cluster_codes",
    "connect",
    "percentile_interval",
    "wilson",
    "write_csv",
    "write_json",
]

SEED = 20261224
MIN_N = 30
THREADS = 2
DIGITS = 6


def connect() -> duckdb.DuckDBPyConnection:
    """The warehouse, opened read-only."""
    path = config.warehouse_path()
    if not path.is_file():
        raise FileNotFoundError(f"no warehouse at {path}; run `uv run vnjobs build` first")
    return duckdb.connect(
        str(path),
        read_only=True,
        config={"memory_limit": config.DUCKDB_MEMORY_LIMIT, "threads": THREADS},
    )


def cluster_codes(company_key: pd.Series, posting_id: pd.Series) -> np.ndarray:
    """One integer per resampling cluster: the company, or the posting when it has none.

    The result depends only on the values, not on the order in which the database returns rows,
    as long as the rows themselves are ordered.
    """
    labels = company_key.where(company_key.notna(), "posting:" + posting_id.astype(str))
    return pd.factorize(labels, sort=True)[0]


def bootstrap_weights(clusters: int, replicates: int, seed: int = SEED) -> Iterator[np.ndarray]:
    """How often each cluster is drawn in each replicate (sampling with replacement)."""
    rng = np.random.default_rng(seed)
    for _ in range(replicates):
        yield np.bincount(rng.integers(0, clusters, clusters), minlength=clusters)


def percentile_interval(values: np.ndarray) -> tuple[float, float]:
    """95% percentile interval of bootstrap replicates."""
    low, high = np.quantile(values, [0.025, 0.975])
    return float(low), float(high)


def _rounded(value):
    if isinstance(value, dict):
        return {key: _rounded(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_rounded(item) for item in value]
    if isinstance(value, np.generic):
        value = value.item()
    # Adding zero turns -0.0 into 0.0, so that reruns cannot differ by a sign.
    return round(value, DIGITS) + 0.0 if isinstance(value, float) else value


def write_json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(_rounded(content), ensure_ascii=False, indent=2, sort_keys=True)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def write_csv(path: Path, rows: Sequence[dict]) -> None:
    """Rows in the order given; the columns are those of the first row."""
    if not rows:
        raise ValueError(f"nothing to write to {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(_rounded(row) for row in rows)
