"""Cached, read-only access to the published tables.

Pages read nothing but ``config.PUBLISHED_DIR``. A missing or damaged file raises
``DataUnavailable``, which the entry script turns into a message for the visitor.
"""

import json
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from vnjobs import config

# Groups with fewer postings than this are not used to conclude anything.
MIN_N = 30
ALL_ROLES = "Tất cả Data/AI"


class DataUnavailable(Exception):
    """A published file is missing, unreadable or lacks an expected row."""


@st.cache_data(show_spinner="Đang tải dữ liệu…", max_entries=64)
def _read(path: str, stamp: int) -> Any:
    # `stamp` is only part of the cache key: a new export is picked up without a restart.
    if path.endswith(".json"):
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return pd.read_csv(path, encoding="utf-8")


def _load(name: str) -> Any:
    path = config.PUBLISHED_DIR / name
    try:
        return _read(str(path), path.stat().st_mtime_ns)
    except (OSError, ValueError) as error:  # pandas and json parse errors are ValueErrors
        raise DataUnavailable(name) from error


def table(name: str) -> pd.DataFrame:
    return _load(f"{name}.csv")


def document(name: str) -> dict:
    return _load(f"{name}.json")


def optional_table(name: str) -> pd.DataFrame | None:
    """A table that older exports do not have."""
    if not (config.PUBLISHED_DIR / f"{name}.csv").exists():
        return None
    return table(name)


def row(frame: pd.DataFrame, **match: object) -> pd.Series:
    """The single row whose columns equal ``match``."""
    chosen = frame
    for column, value in match.items():
        chosen = chosen[chosen[column] == value]
    if len(chosen) != 1:
        raise DataUnavailable(f"expected one row for {match}, found {len(chosen)}")
    return chosen.iloc[0]
