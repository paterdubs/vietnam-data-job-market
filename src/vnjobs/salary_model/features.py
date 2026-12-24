"""Features of a posting. Everything learned here is learned from the rows given to ``fit``."""

import re
import unicodedata

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer

from vnjobs.salary_model import settings

_HAS_DIGIT = re.compile(r"\S*\d\S*")
_MONEY_WORD = re.compile(r"(?<!\w)(?:triệu|trieu|tr|usd|vnd|vnđ|đồng)(?!\w)|\$")
_MONEY_IN_TITLE = re.compile(
    r"\d[\d.,]*\s*(?:(?:triệu|trieu|tr|m|usd|vnd|vnđ|củ)(?!\w)|\$)"
    r"|\$\s*\d"
    r"|(?:lương|luong|salary|thu nhập|thu nhap|up ?to)\D{0,10}\d"
)


def _folded(title: object) -> str:
    return unicodedata.normalize("NFC", title).lower() if isinstance(title, str) else ""


def states_money(title: object) -> bool:
    """Whether a title seems to quote a salary."""
    return bool(_MONEY_IN_TITLE.search(_folded(title)))


def clean_title(title: object) -> str:
    """The title without any token holding a digit and without currency words.

    Titles often quote the salary, which is the target. Dropping every number is blunter than
    recognising amounts, but cannot miss one written in an unforeseen way.
    """
    return " ".join(_MONEY_WORD.sub(" ", _HAS_DIGIT.sub(" ", _folded(title))).split())


def _record(row, detailed: bool, year: int | None) -> dict[str, float]:
    record = {f"skill={name}": 1.0 for name in row.skills}
    record["skill_count"] = len(row.skills) / 10
    record[f"role={row.role}"] = 1.0
    record["is_tech"] = float(row.is_tech)
    if row.experience_band != settings.UNKNOWN_BAND:
        record[f"experience={row.experience_band}"] = 1.0
    for name, weight in row.provinces:
        if name != settings.UNKNOWN_PROVINCE:
            record[f"province={name}"] = float(weight)
    if detailed:
        record[f"industry={row.industry_group}"] = 1.0
        if row.job_level != settings.UNKNOWN_LEVEL:
            record[f"level={row.job_level}"] = 1.0
    if year is not None:
        record["years_from_2024"] = float(year - 2024)
    return record


class FeatureSpace:
    """Role, experience, province and skills; ``detailed`` adds industry, level and title."""

    def __init__(self, *, detailed: bool, with_year: bool, dense: bool) -> None:
        self.detailed = detailed
        self.with_year = with_year
        self.dense = dense

    def _records(self, frame: pd.DataFrame, years: np.ndarray) -> list[dict[str, float]]:
        return [
            _record(row, self.detailed, int(year) if self.with_year else None)
            for row, year in zip(frame.itertuples(index=False), years, strict=True)
        ]

    def fit(self, frame: pd.DataFrame) -> "FeatureSpace":
        self.table = DictVectorizer().fit(self._records(frame, frame["year"].to_numpy()))
        self.words = self.svd = None
        if not self.detailed:
            return self
        titles = [clean_title(title) for title in frame["title"]]
        words = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=settings.TFIDF_MIN_DF,
            max_features=settings.TFIDF_MAX_FEATURES,
            sublinear_tf=True,
        )
        try:
            matrix = words.fit_transform(titles)
        except ValueError:  # no term is frequent enough, only possible on very small data
            return self
        self.words = words
        size = min(settings.SVD_COMPONENTS, matrix.shape[1] - 1)
        if self.dense and size > 0:
            self.svd = TruncatedSVD(n_components=size, random_state=settings.SEED).fit(matrix)
        return self

    def transform(self, frame: pd.DataFrame, years: np.ndarray):
        """Sparse for linear models, a dense array for trees."""
        table = self.table.transform(self._records(frame, years))
        if self.words is None:
            return table.toarray() if self.dense else table
        matrix = self.words.transform([clean_title(title) for title in frame["title"]])
        if not self.dense:
            return sparse.hstack([table, matrix], format="csr")
        if self.svd is None:
            return np.hstack([table.toarray(), matrix.toarray()])
        return np.hstack([table.toarray(), self.svd.transform(matrix)])
