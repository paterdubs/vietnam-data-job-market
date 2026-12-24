"""Errors, interval calibration and group bootstrap. Salaries in million VND per month."""

import math

import numpy as np

from vnjobs.salary_model import settings


def mae(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.mean(np.abs(actual - predicted)))


def within_share(actual: np.ndarray, predicted: np.ndarray) -> float:
    """Share of predictions off by less than a quarter of the stated salary."""
    return float(np.mean(np.abs(actual - predicted) < settings.WITHIN_SHARE * actual))


def coverage(actual: np.ndarray, low: np.ndarray, high: np.ndarray) -> float:
    return float(np.mean((actual >= low) & (actual <= high)))


def _upper(values: np.ndarray, level: float) -> float:
    """Finite-sample conformal quantile, rounded outwards."""
    rank = min(math.ceil((len(values) + 1) * level), len(values))
    return float(np.sort(values)[rank - 1])


def _lower(values: np.ndarray, level: float) -> float:
    rank = max(math.floor((len(values) + 1) * level), 1)
    return float(np.sort(values)[rank - 1])


def calibrate(family: str, actual_log: np.ndarray, predicted: tuple) -> tuple[float, float]:
    """Log offsets for the interval, from predictions of rows the model had not seen.

    Ridge has no quantiles of its own, so the offsets are residual quantiles around the middle.
    For the quantile models both ends move by one conformal correction.
    """
    low, middle, high = predicted
    if family == "ridge":
        residual = actual_log - middle
        return _lower(residual, settings.LOW_QUANTILE), _upper(residual, settings.HIGH_QUANTILE)
    score = np.maximum(low - actual_log, actual_log - high)
    correction = _upper(score, settings.NOMINAL_COVERAGE)
    return -correction, correction


def interval(family: str, predicted: tuple, offsets: tuple[float, float]) -> tuple:
    """(low, middle, high) in million VND, always in order."""
    low, middle, high = predicted
    if family == "ridge":
        low = high = middle
    low, high = low + offsets[0], high + offsets[1]
    return (
        np.exp(np.minimum(low, middle)),
        np.exp(middle),
        np.exp(np.maximum(high, middle)),
    )


def bootstrap_means(values: np.ndarray, groups: np.ndarray) -> np.ndarray:
    """Means of every column of ``values`` over resamples of whole groups."""
    _, member = np.unique(groups, return_inverse=True)
    sizes = np.bincount(member).astype(float)
    totals = np.stack([np.bincount(member, weights=column) for column in values.T], axis=1)
    rng = np.random.default_rng(settings.SEED)
    means = []
    for _ in range(settings.BOOTSTRAP_REPLICATES):
        draw = rng.integers(0, len(sizes), len(sizes))
        means.append(totals[draw].sum(axis=0) / sizes[draw].sum())
    return np.array(means)


def interval_95(samples: np.ndarray) -> tuple[float, float]:
    low, high = np.percentile(samples, [2.5, 97.5])
    return float(low), float(high)
