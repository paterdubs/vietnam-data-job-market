"""``vnjobs train``: choose, fit and test the salary model and write its results."""

import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from vnjobs import VnjobsError, config
from vnjobs.salary_model import data, models, report, scoring, selection, settings, split
from vnjobs.salary_model.features import states_money
from vnjobs.salary_model.predict import SalaryModel, similar_counts

_DECIMALS = 4


def default_model_dir() -> Path:
    """A folder git ignores; runs with their own interim folder keep their own model."""
    return config.interim_dir() / settings.MODEL_FOLDER


def _rounded(value):
    if isinstance(value, dict):
        return {key: _rounded(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_rounded(item) for item in value]
    if isinstance(value, float):
        return round(value, _DECIMALS)
    return value


def _require_enough(rows: pd.DataFrame, min_rows: int) -> None:
    if len(rows) < min_rows:
        raise VnjobsError(
            f"only {len(rows)} technology postings have a comparable salary; the salary model "
            f"needs at least {min_rows}"
        )


def _fit_final(chosen, train, extra, test, years) -> tuple[models.FittedModel, tuple]:
    rows = selection.training_rows(train, extra, test, chosen.spec)
    model = models.fit(chosen.spec, rows, years)
    predicted = scoring.interval(chosen.spec.family, model.predict(test), chosen.offsets)
    return model, predicted


def _baselines(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    rows = split.leak_free(train, test)
    missing = np.full(len(test), np.nan)
    fitted = {
        "overall_median": models.overall_baseline(rows),
        "role_experience_median": models.cell_baseline(rows),
    }
    return {name: (missing, model.predict(test), missing) for name, model in fitted.items()}


def _unusual(rows: pd.DataFrame) -> pd.Series:
    low = rows["low_million"] < settings.LOW_SALARY_MILLION
    return low | (rows["range_ratio"] >= settings.WIDE_RATIO)


def _sensitivity(chosen: dict, train, extra, test, test_groups, years) -> dict:
    """The chosen candidates fitted and scored again without unusual salary ranges."""
    removed = {
        "low_salary_rows": int((train["low_million"] < settings.LOW_SALARY_MILLION).sum())
        + int((test["low_million"] < settings.LOW_SALARY_MILLION).sum()),
        "wide_range_rows": int((train["range_ratio"] >= settings.WIDE_RATIO).sum())
        + int((test["range_ratio"] >= settings.WIDE_RATIO).sum()),
        "train_rows_removed": int(_unusual(train).sum()),
        "test_rows_removed": int(_unusual(test).sum()),
    }
    keep = ~_unusual(test).to_numpy()
    train, extra = train[~_unusual(train)], extra[~_unusual(extra)]
    test, test_groups = test[keep], test_groups[keep]
    folds = split.folds(split.group_ids(train))
    predicted = _baselines(train, test)
    for name, previous in chosen.items():
        again = selection.cross_validate(previous.spec, train, extra, folds, years)
        predicted[name] = _fit_final(again, train, extra, test, years)[1]
    baseline = report.best_baseline(test, predicted)
    mask = np.ones(len(test), dtype=bool)
    return {
        **removed,
        "best_baseline": baseline,
        "test": report.evaluate_subset(test, test_groups, predicted, mask, baseline),
    }


def _write_csv(path: Path, table: pd.DataFrame) -> None:
    table.round(_DECIMALS).to_csv(path, index=False, encoding="utf-8", lineterminator="\n")


def _save_model(model_dir: Path, model: SalaryModel) -> int:
    model_dir.mkdir(parents=True, exist_ok=True)
    path = model_dir / settings.MODEL_FILE
    joblib.dump(model, path, compress=3)
    meta = {"format": settings.MODEL_FORMAT, "scikit_learn": sklearn.__version__}
    (model_dir / settings.MODEL_META_FILE).write_text(json.dumps(meta), encoding="utf-8")
    return path.stat().st_size


def run(
    results_dir: Path | None = None,
    model_dir: Path | None = None,
    min_rows: int = settings.MIN_ROWS,
    salary_data: data.SalaryData | None = None,
) -> dict:
    """Train on the warehouse and write ``model_*`` results and the model of the web form."""
    started = time.perf_counter()
    results_dir = results_dir or config.RESULTS_DIR
    loaded = salary_data or data.load()
    rows = loaded.rows
    _require_enough(rows, min_rows)

    groups = split.group_ids(rows)
    is_test = split.holdout_mask(groups)
    train, test, test_groups = rows[~is_test], rows[is_test], groups[is_test]
    extra = split.leak_free(loaded.extra, test)
    years = models.Years(loaded.price_index, int(train["year"].max()))
    folds = split.folds(groups[~is_test])

    chosen, candidates = {}, []
    for name in report.MODELS:
        chosen[name], table = selection.search(name == "full", train, extra, folds, years)
        candidates += table
        print(f"train: chose {chosen[name].spec.family} for the {name} version", flush=True)

    # Every choice is made above; the test rows are only scored from here on.
    predicted = _baselines(train, test)
    fitted = {}
    for name in report.MODELS:
        fitted[name], predicted[name] = _fit_final(chosen[name], train, extra, test, years)
    baseline = report.best_baseline(test, predicted)
    evaluated = {
        label: report.evaluate_subset(test, test_groups, predicted, mask, baseline)
        for label, mask in report.subsets(test).items()
        if mask.any()
    }

    web_model = SalaryModel(
        fitted=fitted["form"],
        offsets=chosen["form"].offsets,
        roles=loaded.roles,
        provinces=loaded.provinces,
        skills=loaded.skills,
        similar=similar_counts(rows),
    )
    size = _save_model(model_dir or default_model_dir(), web_model)

    metrics = {
        "seed": settings.SEED,
        "scikit_learn": sklearn.__version__,
        "data": {
            "tech_rows": len(rows),
            "data_ai_rows": int(rows["is_data_ai"].sum()),
            "data_ai_2025_2026_rows": int(report.subsets(rows)["data_ai_2025_2026"].sum()),
            "extra_rows": len(loaded.extra),
            "titles_stating_money": int(sum(states_money(t) for t in rows["title"])),
            "titles_stating_money_share": float(np.mean([states_money(t) for t in rows["title"]])),
        },
        "split": report.split_summary(rows, train, test, groups, split.leak_free(train, test)),
        "chosen": {
            name: result.row(True) | {"log_offsets": list(result.offsets)}
            for name, result in chosen.items()
        },
        "best_baseline": baseline,
        "test": evaluated,
        "web_gate": report.gate(evaluated["all_tech"]),
        "model_file_bytes": size,
    }
    sensitivity = _sensitivity(chosen, train, extra, test, test_groups, years)

    results_dir.mkdir(parents=True, exist_ok=True)
    for name, content in (("model_metrics", metrics), ("model_sensitivity", sensitivity)):
        text = json.dumps(_rounded(content), ensure_ascii=False, indent=2) + "\n"
        (results_dir / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")
    _write_csv(results_dir / "model_cv.csv", pd.DataFrame(candidates))
    _write_csv(results_dir / "model_errors.csv", report.error_table(test, test_groups, predicted))

    verdict = "passed" if metrics["web_gate"]["passed"] else "not passed"
    print(
        f"train: web gate {verdict}; model file {size / 1e6:.2f} MB; "
        f"{time.perf_counter() - started:.0f} s"
    )
    return metrics
