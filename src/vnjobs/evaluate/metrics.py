"""Score the four extractors against the labelled samples.

``python -m vnjobs.evaluate.metrics`` scores the development split, which the rules were tuned
on. ``--split test`` scores the held-out split. The result files hold counts and ratios only,
never posting text.

Definitions
-----------
* Skills: predicted and labelled sets of canonical names per posting, read from the description
  and the requirements. Micro precision/recall/F1; intervals from a bootstrap over postings.
  The macro average covers skills labelled in at least ``MIN_SUPPORT`` postings of the split,
  and counts the precision of a never predicted skill as 0. ``extra_skills`` are not scored.
* Roles: judged on the title. The main figure counts a Data/AI prediction as correct only when
  the exact role matches. Wilson intervals; bootstrap for F1.
* Salary: correct when every field of the label matches. Provinces: correct when the set of
  post-merger provinces matches.
* Weighted figures scale every item by ``population / sampled`` of its stratum, so they refer
  to distinct postings, titles, salary strings or addresses, not to the number of postings.
"""

import argparse
import csv
import hashlib
import json
import math
import statistics
import subprocess
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path

import duckdb
import numpy as np

from vnjobs import config
from vnjobs.evaluate import sample
from vnjobs.normalize import location, salary
from vnjobs.roles import classify
from vnjobs.skills import extract

Z95 = 1.959963984540054
BOOTSTRAP_ROUNDS = 10_000
BOOTSTRAP_SEED = sample.SEED
MIN_SUPPORT = 10
ERRORS_ANALYSED = 20
THRESHOLDS = {
    "skills": {"precision": 0.90, "recall": 0.80},
    "roles": {"precision": 0.90, "recall": 0.85},
    "salary": {"accuracy": 0.98},
    "provinces": {"accuracy": 0.95},
}
REVIEWED_TASKS = {"roles": ("role",), "skills": ("skills", "extra_skills")}
# Everything that decides a prediction, including the lookup tables of the location parser.
EXTRACTOR_PATHS = (
    "src/vnjobs/skills",
    "src/vnjobs/roles",
    "src/vnjobs/normalize",
    "src/vnjobs/config.py",
    "dbt/seeds/province_map.csv",
    "dbt/seeds/district_map.csv",
)
FIELDS = ("job_title", "salary", "location", "job_description", "requirements")


class EvaluationError(Exception):
    """The labels, the data or the request do not allow a trustworthy score."""


# --- Labels ------------------------------------------------------------------


def _read_jsonl(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def read_reviews(split: str, task: str, root: Path) -> dict[int, dict]:
    """Reviewer decisions by id. A skipped item has no final label, so it is an error here."""
    path = sample.labels_path(split, task, root).with_name(f"{task}.reviewed.jsonl")
    if not path.is_file():
        return {}
    reviews = {}
    for row in _read_jsonl(path):
        if row.get("decision") not in ("accepted", "edited"):
            raise EvaluationError(
                f"{path.name}: id {row.get('id')} has decision {row.get('decision')!r}; every "
                "reviewed item must be accepted or edited before scoring"
            )
        reviews[row["id"]] = row
    return reviews


def final_labels(split: str, task: str, root: Path) -> list[dict]:
    """Draft labels with every reviewed label applied."""
    drafts = sample.load_labels(split, task, root)
    keys = REVIEWED_TASKS.get(task)
    if not keys:
        return drafts
    reviews = read_reviews(split, task, root)
    unknown = set(reviews) - {row["id"] for row in drafts}
    if unknown:
        raise EvaluationError(f"{task}: {len(unknown)} reviewed ids have no draft label")
    if reviews and len(reviews) != len(drafts):
        raise EvaluationError(f"{task}: only {len(reviews)} of {len(drafts)} items are reviewed")
    return [
        {**row, **{key: reviews[row["id"]][key] for key in keys}, "reviewed": True}
        if row["id"] in reviews
        else dict(row)
        for row in drafts
    ]


def _differs(task: str, draft: Mapping, review: Mapping) -> bool:
    if task == "roles":
        return draft["role"] != review["role"]
    return any(set(draft[key]) != set(review[key]) for key in REVIEWED_TASKS[task])


def review_facts(split: str, task: str, root: Path) -> dict | None:
    """What the review changed, computed from the files; None when nobody reviewed the split."""
    reviews = read_reviews(split, task, root)
    if not reviews:
        return None
    drafts = {row["id"]: row for row in sample.load_labels(split, task, root)}
    changed = sum(_differs(task, drafts[key], review) for key, review in reviews.items())
    times = sorted(datetime.fromisoformat(r["reviewed_at"]) for r in reviews.values())
    gaps = [
        (later - earlier).total_seconds() for earlier, later in zip(times, times[1:], strict=False)
    ]
    facts = {
        "reviewed": len(reviews),
        "changed": changed,
        "changed_share": changed / len(reviews),
        "median_seconds_between_saves": statistics.median(gaps) if gaps else None,
    }
    if task == "roles":
        facts["blind"] = sum(bool(r.get("blind")) for r in reviews.values())
        facts["first_choice_differs"] = sum(
            r.get("first_choice") is not None and r["first_choice"] != drafts[key]["role"]
            for key, r in reviews.items()
        )
    else:
        for name in REVIEWED_TASKS[task]:
            added = sum(len(set(r[name]) - set(drafts[k][name])) for k, r in reviews.items())
            removed = sum(len(set(drafts[k][name]) - set(r[name])) for k, r in reviews.items())
            facts[f"{name}_added"], facts[f"{name}_removed"] = added, removed
    return facts


# --- Statistics --------------------------------------------------------------


def ratio(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator else None


def wilson(successes: int, total: int) -> list[float] | None:
    """95% Wilson score interval of a proportion."""
    if not total:
        return None
    share = successes / total
    scale = 1 + Z95**2 / total
    centre = (share + Z95**2 / (2 * total)) / scale
    half = Z95 * math.sqrt(share * (1 - share) / total + Z95**2 / (4 * total**2)) / scale
    return [max(0.0, centre - half), min(1.0, centre + half)]


def prf(true_positive: float, predicted: float, actual: float) -> dict:
    """Precision, recall and F1 from the number of hits, predictions and labels."""
    return {
        "precision": ratio(true_positive, predicted),
        "recall": ratio(true_positive, actual),
        "f1": ratio(2 * true_positive, predicted + actual),
    }


def bootstrap(counts: np.ndarray) -> dict[str, list[float]]:
    """Percentile intervals; ``counts`` holds (hits, predictions, labels) per item."""
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    size = len(counts)
    totals = np.empty((BOOTSTRAP_ROUNDS, 3))
    for start in range(0, BOOTSTRAP_ROUNDS, 1000):
        rows = min(1000, BOOTSTRAP_ROUNDS - start)
        totals[start : start + rows] = counts[rng.integers(0, size, (rows, size))].sum(axis=1)
    hits, predicted, actual = totals.T
    intervals = {}
    for name, top, bottom in (
        ("precision", hits, predicted),
        ("recall", hits, actual),
        ("f1", 2 * hits, predicted + actual),
    ):
        values = top[bottom > 0] / bottom[bottom > 0]
        if values.size:
            intervals[name] = [float(v) for v in np.percentile(values, [2.5, 97.5])]
    return intervals


def weighted_prf(counts: np.ndarray, weights: Sequence[float]) -> dict:
    hits, predicted, actual = (np.asarray(weights)[:, None] * counts).sum(axis=0)
    return prf(float(hits), float(predicted), float(actual))


def weighted_share(flags: Sequence[bool], weights: Sequence[float]) -> float | None:
    return ratio(sum(w for flag, w in zip(flags, weights, strict=True) if flag), sum(weights))


def stratum_weights(plan: Mapping, task: str, ids: Sequence[int]) -> list[float]:
    block = plan["tasks"][task]
    if set(map(int, block["samples"])) != set(ids):
        raise EvaluationError(f"{task}: the labelled ids are not the ids of plan.json")
    weights = []
    for identifier in ids:
        stratum = block["strata"][block["samples"][str(identifier)]]
        weights.append(stratum["population"] / stratum["sampled"])
    return weights


# --- Scores ------------------------------------------------------------------


def predict_skills(content: Mapping[str, str]) -> set[str]:
    return set(extract.extract_posting_skills(content["job_description"], content["requirements"]))


def _skill_counts(pairs: Sequence[tuple[set, set]]) -> np.ndarray:
    return np.array([(len(p & t), len(p), len(t)) for p, t in pairs], dtype=float)


def _skill_block(pairs: Sequence[tuple[set, set]], weights: Sequence[float]) -> dict:
    counts = _skill_counts(pairs)
    hits, predicted, actual = (int(v) for v in counts.sum(axis=0))
    return {
        "n": len(pairs),
        "tp": hits,
        "fp": predicted - hits,
        "fn": actual - hits,
        **prf(hits, predicted, actual),
        "ci95": bootstrap(counts),
        "weighted": weighted_prf(counts, weights),
        "exact_postings": sum(p == t for p, t in pairs),
    }


def score_skills(
    labels: Sequence[Mapping],
    predictions: Mapping[int, set],
    weights: Sequence[float],
    domains: Sequence[str],
) -> tuple[dict, list[dict], list[dict]]:
    """Return the summary, the per skill table and the errors."""
    pairs = [(predictions[row["id"]], set(row["skills"])) for row in labels]
    unknown = set().union(*(p | t for p, t in pairs)) - set(sample.SKILLS)
    if unknown:
        raise EvaluationError(f"skills: {len(unknown)} names are not canonical")
    summary = _skill_block(pairs, weights)
    summary["canonical_skills"] = len(sample.SKILLS)
    summary["by_domain"] = {
        domain: _skill_block(
            [pair for pair, d in zip(pairs, domains, strict=True) if d == domain],
            [w for w, d in zip(weights, domains, strict=True) if d == domain],
        )
        for domain in sorted(set(domains))
    }
    table = []
    for name in sample.SKILLS:
        hits = sum(name in p and name in t for p, t in pairs)
        predicted = sum(name in p for p, _ in pairs)
        actual = sum(name in t for _, t in pairs)
        if predicted or actual:
            row = {"skill": name, "support": actual, "predicted": predicted, "tp": hits}
            table.append({**row, **prf(hits, predicted, actual)})
    supported = [row for row in table if row["support"] >= MIN_SUPPORT]
    summary["macro"] = {
        "min_support": MIN_SUPPORT,
        "skills": len(supported),
        **{
            key: ratio(sum(row[key] or 0.0 for row in supported), len(supported))
            for key in ("precision", "recall", "f1")
        },
    }
    extra = sum(len(row["extra_skills"]) for row in labels)
    listed = sum(len(row["skills"]) for row in labels)
    summary["unmeasured"] = {
        "extra_skill_labels": extra,
        "postings_with_extra_skills": sum(bool(row["extra_skills"]) for row in labels),
        "share_of_all_skill_labels": ratio(extra, extra + listed),
    }
    errors = [
        {"task": "skills", "id": row["id"], "kind": kind, "label": name}
        for row, (predicted, truth) in zip(labels, pairs, strict=True)
        for kind, names in (("fp", predicted - truth), ("fn", truth - predicted))
        for name in sorted(names)
    ]
    return summary, table, errors


def _role_block(pairs: Sequence[tuple[bool, bool, bool]], weights: Sequence[float]) -> dict:
    """``pairs`` holds (correct positive, predicted positive, labelled positive) per title."""
    counts = np.array(pairs, dtype=float)
    hits, predicted, actual = (int(v) for v in counts.sum(axis=0))
    intervals = {
        "precision": wilson(hits, predicted),
        "recall": wilson(hits, actual),
        "f1": bootstrap(counts).get("f1"),
    }
    return {
        "tp": hits,
        "predicted": predicted,
        "actual": actual,
        **prf(hits, predicted, actual),
        "ci95": intervals,
        "weighted": weighted_prf(counts, weights),
    }


def score_roles(
    labels: Sequence[Mapping], predictions: Mapping[int, str], weights: Sequence[float]
) -> tuple[dict, list[dict]]:
    truth = [row["role"] for row in labels]
    guess = [predictions[row["id"]] for row in labels]
    both = list(zip(truth, guess, strict=True))
    correct = [t == g for t, g in both]
    other = classify.OTHER
    summary = {
        "n": len(labels),
        "correct": sum(correct),
        "accuracy": ratio(sum(correct), len(labels)),
        "accuracy_ci95": wilson(sum(correct), len(labels)),
        "accuracy_weighted": weighted_share(correct, weights),
        "data_ai_exact": _role_block(
            [(t == g != other, g != other, t != other) for t, g in both], weights
        ),
        "data_ai_binary": _role_block(
            [(t != other and g != other, g != other, t != other) for t, g in both], weights
        ),
        "by_role": {
            role: _role_block([(t == g == role, g == role, t == role) for t, g in both], weights)
            for role in sample.ROLES
        },
        # Rows are the labelled role, columns the predicted one, both in ``sample.ROLES`` order.
        "confusion": [[both.count((t, g)) for g in sample.ROLES] for t in sample.ROLES],
    }
    errors = [
        {"task": "roles", "id": row["id"], "kind": "wrong", "label": f"{t} -> {g}"}
        for row, (t, g) in zip(labels, both, strict=True)
        if t != g
    ]
    return summary, errors


def _accuracy_block(flags: Sequence[bool], weights: Sequence[float]) -> dict:
    return {
        "correct": sum(flags),
        "accuracy": ratio(sum(flags), len(flags)),
        "ci95": wilson(sum(flags), len(flags)),
        "weighted": weighted_share(flags, weights),
    }


def predict_salary(value: str) -> dict:
    parsed = salary.parse_salary(value)
    record = {name: getattr(parsed, name) for name in sample.SALARY_FIELDS}
    return {k: str(v) if isinstance(v, str) else v for k, v in record.items()}


def score_salary(
    labels: Sequence[Mapping], predictions: Mapping[int, Mapping], weights: Sequence[float]
) -> tuple[dict, list[dict]]:
    wrong_fields = [
        [f for f in sample.SALARY_FIELDS if row[f] != predictions[row["id"]][f]] for row in labels
    ]
    summary = {
        "n": len(labels),
        **_accuracy_block([not fields for fields in wrong_fields], weights),
        "status_only": _accuracy_block(
            ["status" not in fields for fields in wrong_fields], weights
        ),
        "wrong_by_field": {
            name: sum(name in fields for fields in wrong_fields) for name in sample.SALARY_FIELDS
        },
    }
    errors = [
        {"task": "salary", "id": row["id"], "kind": "wrong", "label": "+".join(fields)}
        for row, fields in zip(labels, wrong_fields, strict=True)
        if fields
    ]
    return summary, errors


def _province_sets(entries: Sequence[Mapping]) -> tuple[set, set]:
    new = {entry["province"] for entry in entries}
    full = {(entry["province"], frozenset(entry["old_provinces"])) for entry in entries}
    return new, full


def predict_provinces(value: str) -> list[dict]:
    return [
        {"province": share.province, "old_provinces": list(share.old_provinces)}
        for share in location.parse_location(value)
    ]


def score_provinces(
    labels: Sequence[Mapping], predictions: Mapping[int, list], weights: Sequence[float]
) -> tuple[dict, list[dict]]:
    pairs = [
        (_province_sets(row["provinces"]), _province_sets(predictions[row["id"]])) for row in labels
    ]
    new_right = [t[0] == p[0] for t, p in pairs]
    all_right = [t[1] == p[1] for t, p in pairs]
    summary = {
        "n": len(labels),
        **_accuracy_block(new_right, weights),
        "with_old_provinces": _accuracy_block(all_right, weights),
    }
    errors = [
        {
            "task": "provinces",
            "id": row["id"],
            "kind": "old_only" if new_ok else "wrong",
            "label": "",
        }
        for row, new_ok, ok in zip(labels, new_right, all_right, strict=True)
        if not ok
    ]
    return summary, errors


def pick_errors(errors: Sequence[Mapping], limit: int = ERRORS_ANALYSED) -> list[dict]:
    """Take errors from the tasks in turn, in a fixed pseudo-random order within each."""
    queues = [
        sorted(
            (e for e in errors if e["task"] == task),
            key=lambda e: hashlib.sha256(
                f"{BOOTSTRAP_SEED}:{task}:{e['id']}:{e['kind']}:{e['label']}".encode()
            ).hexdigest(),
        )
        for task in sample.TASKS
    ]
    chosen: list[dict] = []
    depth = 0
    while len(chosen) < limit and any(depth < len(queue) for queue in queues):
        chosen += [dict(queue[depth]) for queue in queues if depth < len(queue)]
        depth += 1
    return chosen[:limit]


# --- Run ---------------------------------------------------------------------


def load_content(ids: Sequence[int], raw_file: Path) -> dict[int, dict[str, str]]:
    """The raw fields, exactly as the pipeline sees them. They are never written out."""
    with duckdb.connect(config={"memory_limit": "1GB", "threads": 2}) as connection:
        rows = connection.execute(
            f"select id, {', '.join(FIELDS)} from read_parquet(?) "
            "where id in (select unnest(?::bigint[]))",
            [str(raw_file), sorted(set(ids))],
        ).fetchall()
    content = {
        row[0]: {name: value or "" for name, value in zip(FIELDS, row[1:], strict=True)}
        for row in rows
    }
    if missing := set(ids) - set(content):
        raise EvaluationError(f"{len(missing)} sampled ids are not in {raw_file.name}")
    return content


def evaluate(split: str, root: Path, raw_file: Path) -> tuple[dict, list[dict], list[dict]]:
    """Return the summary, the per skill table and every error of one split."""
    plan = sample.load_plan(split, root)
    labels = {task: final_labels(split, task, root) for task in sample.TASKS}
    content = load_content([row["id"] for rows in labels.values() for row in rows], raw_file)
    ids = {task: [row["id"] for row in rows] for task, rows in labels.items()}
    weights = {task: stratum_weights(plan, task, ids[task]) for task in sample.TASKS}
    samples = plan["tasks"]["skills"]["samples"]

    skills, table, skill_errors = score_skills(
        labels["skills"],
        {i: predict_skills(content[i]) for i in ids["skills"]},
        weights["skills"],
        [samples[str(i)].split("|")[0] for i in ids["skills"]],
    )
    roles, role_errors = score_roles(
        labels["roles"],
        {i: classify.classify_title(content[i]["job_title"]).role for i in ids["roles"]},
        weights["roles"],
    )
    pay, salary_errors = score_salary(
        labels["salary"],
        {i: predict_salary(content[i]["salary"]) for i in ids["salary"]},
        weights["salary"],
    )
    places, province_errors = score_provinces(
        labels["provinces"],
        {i: predict_provinces(content[i]["location"]) for i in ids["provinces"]},
        weights["provinces"],
    )
    summary = {"skills": skills, "roles": roles, "salary": pay, "provinces": places}
    errors = skill_errors + role_errors + salary_errors + province_errors
    return summary, table, errors


def _verdicts(summary: Mapping) -> list[dict]:
    rows = []
    for task, limits in THRESHOLDS.items():
        block = summary[task]["data_ai_exact"] if task == "roles" else summary[task]
        for metric, threshold in limits.items():
            interval = block["ci95"][metric] if metric != "accuracy" else block["ci95"]
            rows.append(
                {
                    "task": task,
                    "metric": metric,
                    "value": block[metric],
                    "ci95": interval,
                    "threshold": threshold,
                    "passed": block[metric] is not None and block[metric] >= threshold,
                }
            )
    return rows


def _git(*arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=config.PROJECT_ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def _digest(path: Path) -> str:
    # Line endings are normalised so that a checkout on another system gives the same value.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def provenance(split: str, root: Path) -> dict:
    changed = _git("status", "--porcelain", "--", *EXTRACTOR_PATHS)
    return {
        "split": split,
        "date": date.today().isoformat(),
        "extractor_commit": _git("rev-parse", "HEAD"),
        "extractor_has_local_changes": bool(changed),
        "sample_seed": sample.SEED,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_rounds": BOOTSTRAP_ROUNDS,
        "label_files_sha256": {
            path.name: _digest(path) for path in sorted((root / split).glob("*.json*"))
        },
    }


def write_results(result: Mapping, table: Sequence[Mapping], folder: Path, split: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    (folder / f"eval_{split}.json").write_text(text, encoding="utf-8", newline="\n")
    path = folder / f"eval_{split}_skills.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        columns = ("skill", "support", "predicted", "tp", "precision", "recall", "f1")
        writer = csv.DictWriter(handle, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=sample.SPLITS, default="dev")
    parser.add_argument("--overwrite", action="store_true", help="replace existing test results")
    parser.add_argument("--errors-to", type=Path, help="also write every error (ids, no text)")
    parser.add_argument("--labels-dir", type=Path, default=sample.LABELS_DIR)
    parser.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR)
    parser.add_argument(
        "--raw-file", type=Path, default=config.RAW_DIR / config.POSTINGS_FILE.filename
    )
    options = parser.parse_args(arguments)
    split = options.split
    target = options.results_dir / f"eval_{split}.json"
    if split == "test" and target.exists() and not options.overwrite:
        raise SystemExit(
            f"{target} already exists. The test split is scored once; pass --overwrite only to "
            "reproduce the same run."
        )
    summary, table, errors = evaluate(split, options.labels_dir, options.raw_file)
    result = {
        **provenance(split, options.labels_dir),
        "verdicts": _verdicts(summary),
        "tasks": summary,
        "review": {t: review_facts(split, t, options.labels_dir) for t in REVIEWED_TASKS},
        "error_counts": {task: sum(e["task"] == task for e in errors) for task in sample.TASKS},
    }
    write_results(result, table, options.results_dir, split)
    if options.errors_to:
        dump = {"analysed": pick_errors(errors), "all": errors}
        options.errors_to.write_text(json.dumps(dump, ensure_ascii=False), encoding="utf-8")
    for row in result["verdicts"]:
        low, high = row["ci95"] or (float("nan"), float("nan"))
        print(
            f"{split} {row['task']} {row['metric']}: {row['value']:.4f} "
            f"[{low:.4f}, {high:.4f}] threshold {row['threshold']} "
            f"{'pass' if row['passed'] else 'FAIL'}"
        )


if __name__ == "__main__":
    main()
