"""Splits that keep postings of one company or one text on one side.

Two postings sharing a company or a description are in one group, and a group is never divided.
Postings with the same title and the same salary at different companies are often copies too.
Joining them into the groups would chain a fifth of the data into one group, so instead they are
removed from the training side whenever their twin is on the side being scored.
"""

import re
import unicodedata

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from vnjobs.salary_model import settings


def _present(value: object) -> bool:
    return isinstance(value, str) and value != ""


def normalise_title(title: object) -> str:
    """NFC, lower case, punctuation folded to single spaces."""
    if not _present(title):
        return ""
    folded = unicodedata.normalize("NFC", title).casefold()
    return " ".join(re.sub(r"[\W_]+", " ", folded).split())


def near_keys(frame: pd.DataFrame) -> list[tuple | None]:
    """(title, salary) of every row; None for rows without a title, which match nothing."""
    keys = zip(frame["title"], frame["low_million"], frame["salary"], strict=True)
    result = []
    for title, low, salary in keys:
        normal = normalise_title(title)
        result.append((normal, round(low, 6), round(salary, 6)) if normal else None)
    return result


def group_ids(frame: pd.DataFrame) -> np.ndarray:
    """Connected components of the rows linked by a shared company or a shared text."""
    parent = list(range(len(frame)))

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for column in ("company_key", "content_md5"):
        first: dict[str, int] = {}
        for index, value in enumerate(frame[column]):
            if _present(value):
                parent[find(index)] = find(first.setdefault(value, index))
    return np.array([find(index) for index in range(len(frame))])


def holdout_mask(groups: np.ndarray) -> np.ndarray:
    """True for the rows of the test set: whole groups until the share of rows is reached."""
    names, sizes = np.unique(groups, return_counts=True)
    order = np.random.default_rng(settings.SEED).permutation(len(names))
    reached = np.cumsum(sizes[order])
    count = int(np.searchsorted(reached, settings.TEST_SHARE * len(groups))) + 1
    return np.isin(groups, names[order[:count]])


def folds(groups: np.ndarray) -> list[np.ndarray]:
    """Validation row positions of each fold."""
    splitter = GroupKFold(n_splits=settings.FOLDS, shuffle=True, random_state=settings.SEED)
    return [validation for _, validation in splitter.split(groups, groups=groups)]


def leak_free(train: pd.DataFrame, scored: pd.DataFrame) -> pd.DataFrame:
    """``train`` without rows sharing a company, a text or a title with salary with ``scored``."""
    companies = {value for value in scored["company_key"] if _present(value)}
    texts = {value for value in scored["content_md5"] if _present(value)}
    twins = {key for key in near_keys(scored) if key is not None}
    keep = [
        company not in companies and text not in texts and key not in twins
        for company, text, key in zip(
            train["company_key"], train["content_md5"], near_keys(train), strict=True
        )
    ]
    return train[np.array(keep, dtype=bool)]
