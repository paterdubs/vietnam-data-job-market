"""Benchmark on made-up postings with known copies, plus the saved report against its results."""

import sys
import unicodedata

import numpy as np
import pandas as pd
import pytest
from scipy import sparse
from sklearn.neighbors import KNeighborsRegressor

from vnjobs import config

sys.path.insert(0, str(config.PROJECT_ROOT))

from analysis import d_vietjobs_benchmark as bench  # noqa: E402

WORDS = ["kho", "xe", "bếp", "sổ", "máy", "vải", "gỗ", "điện", "nước", "giấy"]


def made_up_frame(originals: int = 60, copies: int = 30) -> pd.DataFrame:
    rows = []
    for number in range(originals):
        word = f"{WORDS[number % 10]} {WORDS[number // 10 % 10]}"
        rows.append(
            {
                "job_title": f"Nhân viên {word} mã{chr(97 + number % 26)}{number}",
                "description": f"Công việc {word} số {number} " + "x" * (number + 1),
                "requirements_text": f"Yêu cầu {word} " + "y" * (number + 1),
                "experience": "1 năm",
                "category": "a" if number % 2 else "b",
                "low": 8.0 + number % 5,
                "high": 12.0 + number % 5,
            }
        )
    rows += [dict(rows[number]) for number in range(copies)]
    frame = pd.DataFrame(rows)
    return frame.assign(salary=(frame["low"] + frame["high"]) / 2)


@pytest.fixture(scope="module")
def sample() -> bench.Sample:
    return bench.Sample(made_up_frame(), strip_numbers=True)


@pytest.mark.parametrize("scheme", ["exact_group", "content_group", "dedup_random"])
def test_no_copy_of_a_test_row_is_in_train(sample, scheme):
    for seed in range(20):
        used, test = sample.split(scheme, seed)
        assert not bench.seen_in_train(sample.exact[used], test).any()
        assert 0 < test.sum() < len(used)


def test_random_split_puts_copies_on_both_sides(sample):
    shares = []
    for seed in range(20):
        used, test = sample.split("random", seed)
        shares.append(bench.seen_in_train(sample.exact[used], test).mean())
    assert np.mean(shares) > 0.3


def test_dedup_keeps_one_row_of_every_text(sample):
    used, _ = sample.split("dedup_random", 1)
    assert len(used) == 60
    assert len(set(sample.exact[used])) == 60


def test_content_groups_join_texts_differing_only_in_form():
    frame = made_up_frame(originals=4, copies=0)
    frame.loc[1, "description"] = unicodedata.normalize(
        "NFD", frame.loc[0, "description"].upper() + " !!!"
    )
    frame.loc[3, "requirements_text"] = frame.loc[2, "requirements_text"] + "."
    groups = bench.content_groups(frame, bench.exact_keys(frame))
    assert groups[0] == groups[1]
    assert groups[2] == groups[3]
    assert groups[0] != groups[2]


def test_empty_requirements_do_not_chain_rows():
    frame = made_up_frame(originals=3, copies=0).assign(requirements_text="")
    groups = bench.content_groups(frame, bench.exact_keys(frame))
    assert len(set(groups)) == 3


def test_exact_keys_ignore_unicode_form():
    frame = made_up_frame(originals=1, copies=1)
    frame.loc[1, "job_title"] = unicodedata.normalize("NFD", frame.loc[0, "job_title"])
    assert len(set(bench.exact_keys(frame))) == 1


def test_vocabulary_and_weights_come_from_train_only():
    frame = made_up_frame(originals=30, copies=0)
    test = np.arange(30) >= 24
    changed = frame.copy()
    changed.loc[test, "description"] = "từ_lạ từ_lạ kho kho kho"
    results = [
        bench.features(bench.counts(data, strip_numbers=True), bench.one_hot(data), test)[0]
        for data in (frame, changed)
    ]
    assert results[0].shape == results[1].shape
    assert np.allclose(results[0].toarray(), results[1].toarray())


@pytest.mark.parametrize(
    "text",
    ["Lương 15 triệu", "luong 15tr", "thu nhập 20-30M", "up to $1,500", "8.000.000 VNĐ"],
)
def test_money_is_removed_before_the_words_are_counted(text):
    document = bench.document((text, "bán hàng", ""), strip_numbers=True)
    assert not any(character.isdigit() for character in document)
    assert "triệu" not in document.split()
    assert "bán hàng" in document


def test_numbers_are_kept_in_the_comparison_variant():
    assert "15" in bench.document(("Lương 15 triệu", "", ""), strip_numbers=False)


def test_filter_counts_each_removed_row_once():
    frame = pd.DataFrame(
        {"low": [0, 0, 5, 9, 10, 20, np.nan], "high": [0, 4, 0, 7, 300, 30, np.nan]}
    )
    kept, removed = bench.filter_salaries(frame, 200)
    assert removed == {"not_stated": 2, "one_sided": 2, "low_above_high": 1, "above_cap": 1}
    assert kept["salary"].tolist() == [25.0]
    assert len(bench.filter_salaries(frame, None)[0]) == 2


def test_metrics_on_known_values():
    result = bench.metrics(np.array([10.0, 20.0]), np.array([13.0, 16.0]))
    assert result["mae"] == pytest.approx(3.5)
    assert result["rmse"] == pytest.approx(np.sqrt(12.5))
    assert result["r2"] == pytest.approx(0.5)


def test_copy_gap_compares_the_two_kinds_of_test_row():
    absolute = np.tile([1.0, 1.0, 3.0, 3.0], 50)
    copied = np.tile([True, True, False, False], 50)
    gap = bench.copy_gap(absolute, copied, np.arange(200))
    assert gap["difference"] == pytest.approx(-2.0)
    assert (gap["n_with_copy"], gap["n_without_copy"]) == (100, 100)


def test_neighbour_model_recalls_copies_only_when_they_are_in_train(sample):
    leaky = bench.evaluate(sample, "random", 3, ["knn"])
    clean = bench.evaluate(sample, "exact_group", 3, ["knn"])
    copied = leaky["copied"]["exact"]
    errors = np.abs(leaky["actual"] - leaky["predicted"]["knn"])
    assert errors[copied].max() < 1e-3
    assert bench.metrics(clean["actual"], clean["predicted"]["knn"])["mae"] > errors[copied].mean()


def test_neighbour_mean_matches_the_library(monkeypatch):
    generator = np.random.default_rng(0)
    matrix = sparse.random(80, 60, density=0.3, random_state=1, format="csr")
    target = generator.normal(2.5, 0.3, 60)
    monkeypatch.setattr(bench, "DENSE_TERMS", 10)
    monkeypatch.setattr(bench, "BATCH", 7)
    library = KNeighborsRegressor(
        n_neighbors=bench.NEIGHBOURS, weights="distance", metric="cosine", algorithm="brute"
    ).fit(matrix[:60], target)
    result = bench.neighbour_mean(matrix[:60], matrix[60:], target)
    assert result == pytest.approx(library.predict(matrix[60:]), rel=1e-4)


def test_saved_report_is_exactly_the_saved_results():
    report = config.PROJECT_ROOT / "reports" / "vietjobs_benchmark.md"
    expected = bench.render(*bench.read_results(config.RESULTS_DIR))
    assert report.read_text(encoding="utf-8") == expected


def test_saved_results_agree_with_each_other():
    summary, means, _ = bench.read_results(config.RESULTS_DIR)
    data = summary["data"]
    assert data["raw_rows"] == config.VIETJOBS_FILE.rows
    assert data["rows"] + sum(data["removed"].values()) == data["raw_rows"]
    assert data["distinct_rows"] + data["duplicate_rows"] == data["rows"]
    leak_free = [r for r in means if r["scheme"] != "random" and r["variant"] == "main"]
    assert all(r["exact_copy_share"] == 0 for r in leak_free)


def test_report_is_short_and_names_no_internal_process():
    text = (config.PROJECT_ROOT / "reports" / "vietjobs_benchmark.md").read_text("utf-8")
    assert sum(1 for word in text.split() if word.strip("|-#*")) <= 950
    for word in ("vượt bài báo", "T19", "worker", "agent"):
        assert word not in text.casefold()
