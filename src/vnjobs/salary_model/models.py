"""The two model families, fitted on log salary, and the two median baselines."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

from vnjobs.salary_model import settings
from vnjobs.salary_model.features import FeatureSpace


@dataclass(frozen=True)
class Spec:
    """One candidate. ``detailed`` is the full version, otherwise only the web form inputs."""

    family: str  # "ridge" or "boosting"
    params: tuple[tuple[str, float], ...]
    year_mode: str = "none"
    with_extra: bool = False
    detailed: bool = False

    @property
    def label(self) -> str:
        return " ".join(f"{name}={value:g}" for name, value in self.params)


@dataclass(frozen=True)
class Years:
    """Price levels for the ``deflate`` mode and the year assumed for a form profile."""

    price_index: dict[int, float]
    reference_year: int

    def index(self, years: np.ndarray) -> np.ndarray:
        """Price index of each year; a later year without one takes the last known."""
        known = sorted(self.price_index)
        return np.array([self.price_index[max(k for k in known if k <= y)] for y in years])

    def offset(self, years: np.ndarray) -> np.ndarray:
        """Log price level relative to the reference year."""
        reference = self.index(np.array([self.reference_year]))
        return np.log(self.index(years) / reference)


@dataclass
class FittedModel:
    spec: Spec
    years: Years
    space: FeatureSpace
    middle: object
    low: object = None
    high: object = None

    def _scoring_years(self, frame: pd.DataFrame) -> np.ndarray:
        # A visitor of the web form gives no year: score the form version the way it is used.
        if self.spec.detailed:
            return frame["year"].to_numpy()
        return np.full(len(frame), self.years.reference_year)

    def predict(self, frame: pd.DataFrame) -> tuple[np.ndarray, ...]:
        """Log (low, middle, high) in nominal money; low and high are NaN without quantiles."""
        years = self._scoring_years(frame)
        matrix = self.space.transform(frame, years)
        shift = self.years.offset(years) if self.spec.year_mode == "deflate" else 0.0
        missing = np.full(len(frame), np.nan)
        return tuple(
            missing if model is None else model.predict(matrix) + shift
            for model in (self.low, self.middle, self.high)
        )


def _boosting(spec: Spec, quantile: float, matrix, target) -> HistGradientBoostingRegressor:
    params = {name: value for name, value in spec.params}
    return HistGradientBoostingRegressor(
        loss="quantile",
        quantile=quantile,
        early_stopping=False,
        random_state=settings.SEED,
        max_leaf_nodes=int(params["max_leaf_nodes"]),
        max_iter=int(params["max_iter"]),
        min_samples_leaf=int(params["min_samples_leaf"]),
        learning_rate=params["learning_rate"],
    ).fit(matrix, target)


def fit(spec: Spec, train: pd.DataFrame, years: Years, *, interval: bool = True) -> FittedModel:
    """Fit features and model on ``train`` only. Without ``interval`` the two outer quantile
    models, which the middle does not depend on, are skipped."""
    space = FeatureSpace(
        detailed=spec.detailed,
        with_year=spec.year_mode == "feature",
        dense=spec.family == "boosting",
    ).fit(train)
    own_years = train["year"].to_numpy()
    matrix = space.transform(train, own_years)
    target = np.log(train["salary"].to_numpy())
    if spec.year_mode == "deflate":
        target = target - years.offset(own_years)
    if spec.family == "ridge":
        middle = Ridge(alpha=dict(spec.params)["alpha"], tol=1e-6).fit(matrix, target)
        return FittedModel(spec, years, space, middle)
    low = high = None
    if interval:
        low = _boosting(spec, settings.LOW_QUANTILE, matrix, target)
        high = _boosting(spec, settings.HIGH_QUANTILE, matrix, target)
    middle = _boosting(spec, 0.5, matrix, target)
    return FittedModel(spec, years, space, middle, low, high)


@dataclass(frozen=True)
class MedianBaseline:
    """Median salary of the role and experience cell, falling back to experience, then all."""

    overall: float
    by_cell: dict[tuple[str, str], float]
    by_experience: dict[str, float]

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        return np.array(
            [
                self.by_cell.get((role, band), self.by_experience.get(band, self.overall))
                for role, band in zip(frame["role"], frame["experience_band"], strict=True)
            ]
        )


def _medians(train: pd.DataFrame, columns: list[str]) -> dict:
    groups = train.groupby(columns)["salary"].agg(["median", "size"])
    return groups.loc[groups["size"] >= settings.BASELINE_MIN_CELL, "median"].to_dict()


def overall_baseline(train: pd.DataFrame) -> MedianBaseline:
    return MedianBaseline(float(train["salary"].median()), {}, {})


def cell_baseline(train: pd.DataFrame) -> MedianBaseline:
    return MedianBaseline(
        float(train["salary"].median()),
        _medians(train, ["role", "experience_band"]),
        _medians(train, ["experience_band"]),
    )
