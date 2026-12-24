"""Cross-validation by group on the training rows, and the choice of the candidate."""

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from vnjobs.salary_model import models, scoring, settings, split
from vnjobs.salary_model.models import Spec, Years


@dataclass(frozen=True)
class CrossValidated:
    spec: Spec
    predicted: tuple[np.ndarray, np.ndarray, np.ndarray]  # out-of-fold logs
    offsets: tuple[float, float]
    mae: float
    within: float
    raw_coverage: float | None
    median_width: float | None

    def row(self, selected: bool) -> dict:
        return {
            "version": "full" if self.spec.detailed else "form",
            "family": self.spec.family,
            "params": self.spec.label,
            "year_mode": self.spec.year_mode,
            "training_data": "tech+other" if self.spec.with_extra else "tech",
            "n": len(self.predicted[1]),
            "mae": self.mae,
            "within_25pct": self.within,
            "raw_interval_coverage": self.raw_coverage,
            "calibrated_median_width": self.median_width,
            "selected": selected,
        }


def training_rows(train: pd.DataFrame, extra: pd.DataFrame, scored: pd.DataFrame, spec: Spec):
    """The rows a model may learn from when ``scored`` is what it will be judged on."""
    pool = pd.concat([train, extra], ignore_index=True) if spec.with_extra else train
    return split.leak_free(pool, scored)


def cross_validate(
    spec: Spec,
    train: pd.DataFrame,
    extra: pd.DataFrame,
    folds: list[np.ndarray],
    years: Years,
    *,
    interval: bool = True,
) -> CrossValidated:
    """``interval=False`` gives the same error without the cost of the boosting interval."""
    predicted = tuple(np.full(len(train), np.nan) for _ in range(3))
    for held in folds:
        validation = train.iloc[held]
        rest = train.drop(train.index[held])
        model = models.fit(
            spec, training_rows(rest, extra, validation, spec), years, interval=interval
        )
        for filled, values in zip(predicted, model.predict(validation), strict=True):
            filled[held] = values
    actual = train["salary"].to_numpy()
    middle = np.exp(predicted[1])
    offsets, raw, width = (np.nan, np.nan), None, None
    if interval or spec.family == "ridge":
        offsets = scoring.calibrate(spec.family, np.log(actual), predicted)
        low, _, high = scoring.interval(spec.family, predicted, offsets)
        width = float(np.median(high - low))
        if spec.family == "boosting":
            raw = scoring.coverage(actual, np.exp(predicted[0]), np.exp(predicted[2]))
    return CrossValidated(
        spec=spec,
        predicted=predicted,
        offsets=offsets,
        mae=scoring.mae(actual, middle),
        within=scoring.within_share(actual, middle),
        raw_coverage=raw,
        median_width=width,
    )


def _best(results: list[CrossValidated]) -> CrossValidated:
    return min(results, key=lambda result: result.mae)


def choose_family(results: list[CrossValidated]) -> CrossValidated:
    """Ridge unless boosting is clearly better."""
    ridge = _best([r for r in results if r.spec.family == "ridge"])
    boosting = _best([r for r in results if r.spec.family == "boosting"])
    return boosting if boosting.mae <= ridge.mae * (1 - settings.BOOSTING_MARGIN) else ridge


def choose_option(default: CrossValidated, others: list[CrossValidated]) -> CrossValidated:
    """The default year handling and training data unless another is clearly better."""
    best = _best([default, *others])
    return best if best.mae <= default.mae * (1 - settings.OPTION_MARGIN) else default


def search(
    detailed: bool,
    train: pd.DataFrame,
    extra: pd.DataFrame,
    folds: list[np.ndarray],
    years: Years,
) -> tuple[CrossValidated, list[dict]]:
    """Family and parameters first, then year handling and training data for the winner."""
    specs = [Spec("ridge", (("alpha", a),), detailed=detailed) for a in settings.RIDGE_ALPHAS]
    specs += [
        Spec("boosting", tuple(params.items()), detailed=detailed)
        for params in settings.BOOSTING_PARAMS
    ]
    first = [cross_validate(spec, train, extra, folds, years) for spec in specs]
    default = choose_family(first)
    options = [
        replace(default.spec, year_mode=mode, with_extra=with_extra)
        for mode in settings.YEAR_MODES
        for with_extra in (False, True)
        if (mode, with_extra) != ("none", False) and (not with_extra or len(extra))
    ]
    second = [cross_validate(spec, train, extra, folds, years, interval=False) for spec in options]
    chosen = choose_option(default, second)
    if chosen.median_width is None:
        full = cross_validate(chosen.spec, train, extra, folds, years)
        second = [full if result is chosen else result for result in second]
        chosen = full
    return chosen, [result.row(result is chosen) for result in [*first, *second]]
