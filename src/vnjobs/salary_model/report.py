"""Turn the test predictions into the tables of the result files."""

import numpy as np
import pandas as pd

from vnjobs.salary_model import scoring, settings, split

MODELS = ("form", "full")
BASELINES = ("overall_median", "role_experience_median")


def subsets(test: pd.DataFrame) -> dict[str, np.ndarray]:
    recent = test["year"].isin((2025, 2026)).to_numpy()
    data_ai = test["is_data_ai"].to_numpy(dtype=bool)
    return {
        "all_tech": np.ones(len(test), dtype=bool),
        "2025_2026": recent,
        "data_ai": data_ai,
        "data_ai_2025_2026": data_ai & recent,
    }


def best_baseline(test: pd.DataFrame, predicted: dict) -> str:
    actual = test["salary"].to_numpy()
    return min(BASELINES, key=lambda name: scoring.mae(actual, predicted[name][1]))


def evaluate_subset(
    test: pd.DataFrame, groups: np.ndarray, predicted: dict, mask: np.ndarray, baseline: str
) -> dict:
    """Metrics of every model on the rows of ``mask``, with group bootstrap intervals."""
    actual = test["salary"].to_numpy()[mask]
    errors = [np.abs(actual - predicted[name][1][mask]) for name in (*MODELS, *BASELINES)]
    covered = [
        ((actual >= predicted[name][0][mask]) & (actual <= predicted[name][2][mask])).astype(float)
        for name in MODELS
    ]
    samples = scoring.bootstrap_means(np.stack([*errors, *covered], axis=1), groups[mask])
    names = (*MODELS, *BASELINES)
    result = {"n": int(mask.sum()), "groups": int(len(np.unique(groups[mask])))}
    result["conclusive"] = result["n"] >= settings.MIN_CONCLUSIVE
    for column, name in enumerate(names):
        low, middle, high = (values[mask] for values in predicted[name])
        entry = {
            "mae": scoring.mae(actual, middle),
            "mae_ci95": scoring.interval_95(samples[:, column]),
            "within_25pct": scoring.within_share(actual, middle),
        }
        if name in MODELS:
            entry["coverage"] = scoring.coverage(actual, low, high)
            entry["coverage_ci95"] = scoring.interval_95(
                samples[:, len(names) + MODELS.index(name)]
            )
            entry["median_width"] = float(np.median(high - low))
            reference = names.index(baseline)
            gain = 1 - samples[:, column] / samples[:, reference]
            entry["mae_improvement"] = 1 - entry["mae"] / scoring.mae(
                actual, predicted[baseline][1][mask]
            )
            entry["mae_improvement_ci95"] = scoring.interval_95(gain)
        result[name] = entry
    return result


def gate(overall: dict) -> dict:
    """The fixed conditions for showing the form version on the web."""
    form = overall["form"]
    low, high = settings.GATE_COVERAGE
    improvement_ok = form["mae_improvement"] >= settings.GATE_IMPROVEMENT
    coverage_ok = low <= form["coverage"] <= high
    return {
        "version": "form",
        "required_improvement": settings.GATE_IMPROVEMENT,
        "improvement": form["mae_improvement"],
        "improvement_passed": bool(improvement_ok),
        "required_coverage": list(settings.GATE_COVERAGE),
        "coverage": form["coverage"],
        "coverage_passed": bool(coverage_ok),
        "passed": bool(improvement_ok and coverage_ok),
    }


def error_table(test: pd.DataFrame, groups: np.ndarray, predicted: dict) -> pd.DataFrame:
    """Error by role, experience, source group, year and Data/AI."""
    actual = test["salary"].to_numpy()
    dimensions = {
        "role": test["role"],
        "experience_band": test["experience_band"],
        "source_group": test["source_group"],
        "year": test["year"].astype(str),
        "data_ai": test["is_data_ai"].map({True: "Data/AI", False: "other technology"}),
    }
    records = []
    for dimension, values in dimensions.items():
        for value in sorted(values.unique()):
            mask = (values == value).to_numpy()
            names = (*MODELS, *BASELINES)
            errors = [np.abs(actual[mask] - predicted[name][1][mask]) for name in names]
            samples = scoring.bootstrap_means(np.stack(errors, axis=1), groups[mask])
            for column, name in enumerate(names):
                low, middle, high = (array[mask] for array in predicted[name])
                ci_low, ci_high = scoring.interval_95(samples[:, column])
                records.append(
                    {
                        "dimension": dimension,
                        "value": value,
                        "model": name,
                        "n": int(mask.sum()),
                        "mae": scoring.mae(actual[mask], middle),
                        "mae_ci_low": ci_low,
                        "mae_ci_high": ci_high,
                        "within_25pct": scoring.within_share(actual[mask], middle),
                        "coverage": scoring.coverage(actual[mask], low, high)
                        if name in MODELS
                        else None,
                        "median_salary": float(np.median(actual[mask])),
                        "mean_error": float(np.mean(middle - actual[mask])),
                        "conclusive": int(mask.sum()) >= settings.MIN_CONCLUSIVE,
                    }
                )
    return pd.DataFrame(records)


def split_summary(
    rows: pd.DataFrame,
    train: pd.DataFrame,
    test: pd.DataFrame,
    groups: np.ndarray,
    purged_train: pd.DataFrame,
) -> dict:
    """Sizes of the split and the counts that show nothing is shared between its sides."""
    shared = {
        column: len(set(purged_train[column].dropna()) & set(test[column].dropna()))
        for column in ("company_key", "content_md5")
    }
    train_keys = set(split.near_keys(purged_train)) - {None}
    shared["title_with_salary"] = len(train_keys & set(split.near_keys(test)))
    _, sizes = np.unique(groups, return_counts=True)
    keys = pd.DataFrame({"key": split.near_keys(rows), "group": groups}).dropna()
    spread = keys.groupby("key")["group"].transform("nunique") > 1
    return {
        "rows": len(rows),
        "groups": int(len(sizes)),
        "largest_group": int(sizes.max()),
        "train_rows": len(train),
        "test_rows": len(test),
        "test_share": len(test) / len(rows),
        "train_rows_after_purge": len(purged_train),
        "near_copy_rows_across_groups": int(spread.sum()),
        "shared_between_train_and_test": shared,
    }
