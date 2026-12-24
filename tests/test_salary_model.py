"""The salary model on made-up postings whose answer is known."""

import json
import re
from dataclasses import replace

import duckdb
import numpy as np
import pandas as pd
import pytest

from vnjobs import VnjobsError, cli, config
from vnjobs.salary_model import (
    data,
    features,
    models,
    predict,
    report,
    scoring,
    selection,
    settings,
    split,
    train,
)

ROLES = ("Data Analyst", "Data Engineer", "Khác")
BANDS = ("1 năm", "3-4 năm")
PROVINCES = ("Hà Nội", "Hồ Chí Minh", "Đà Nẵng")
SKILLS = ("Excel", "Python", "SQL")
ROLE_EFFECT = {"Data Analyst": 1.0, "Data Engineer": 1.3, "Khác": 1.0}
BAND_EFFECT = {"1 năm": 1.0, "3-4 năm": 1.8}
PYTHON_EFFECT = 1.6
NOISE = 0.1


def make_rows(count: int, seed: int, *, is_tech: bool = True, first_id: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    records = []
    for number in range(first_id, first_id + count):
        role, band = str(rng.choice(ROLES)), str(rng.choice(BANDS))
        skills = tuple(name for name in SKILLS if rng.random() < 0.5)
        salary = 10 * ROLE_EFFECT[role] * BAND_EFFECT[band]
        salary *= PYTHON_EFFECT if "Python" in skills else 1.0
        salary *= float(np.exp(rng.normal(0, NOISE)))
        records.append(
            {
                "id": number,
                "year": int(rng.choice((2024, 2025, 2026))),
                "source_group": str(rng.choice(("A", "C"))),
                "is_tech": is_tech,
                "is_data_ai": role != "Khác",
                "role": role,
                "experience_band": band,
                "industry_group": "Công nghệ thông tin",
                "job_level": "Nhân viên",
                "company_key": f"company{rng.integers(0, max(count // 3, 1))}-{seed}",
                "content_md5": f"text{number}",
                # Unique words and a quoted salary, to see that neither reaches the features.
                "title": f"Chuyên viên dữ liệu mã{number} lương {salary:.0f} triệu",
                "salary": salary,
                "low_million": salary / 1.2,
                "range_ratio": 1.44,
                "provinces": ((str(rng.choice(PROVINCES)), 1.0),),
                "skills": skills,
            }
        )
    return pd.DataFrame(records)


def make_data(count: int = 900) -> data.SalaryData:
    return data.SalaryData(
        rows=make_rows(count, seed=1),
        extra=make_rows(150, seed=2, is_tech=False, first_id=10_000),
        price_index={2024: 100.0, 2025: 103.0},
        roles=(*ROLES, "BI"),
        provinces=PROVINCES,
        skills=(*SKILLS, "Spark"),
    )


YEARS = models.Years({2024: 100.0, 2025: 103.0}, 2026)


@pytest.fixture(scope="module")
def small_grid():
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(settings, "RIDGE_ALPHAS", (1.0,))
        quick = {"max_leaf_nodes": 7, "learning_rate": 0.1, "max_iter": 40, "min_samples_leaf": 20}
        monkeypatch.setattr(settings, "BOOSTING_PARAMS", (quick,))
        monkeypatch.setattr(settings, "BOOTSTRAP_REPLICATES", 200)
        yield


@pytest.fixture(scope="module")
def trained(small_grid, tmp_path_factory):
    folder = tmp_path_factory.mktemp("salary")
    metrics = train.run(folder / "results", folder / "model", min_rows=100, salary_data=make_data())
    return folder, metrics


# --- Splitting ----------------------------------------------------------------


def test_groups_join_shared_companies_and_shared_texts_transitively():
    frame = pd.DataFrame(
        {
            "company_key": ["a", "a", "b", None, None, "c"],
            "content_md5": ["1", "2", "2", "3", "3", "4"],
        }
    )

    groups = split.group_ids(frame)

    assert groups[0] == groups[1] == groups[2]
    assert groups[3] == groups[4]
    assert len({groups[0], groups[3], groups[5]}) == 3


def test_missing_values_do_not_link_rows():
    frame = pd.DataFrame({"company_key": [None, None], "content_md5": [None, None]})

    assert len(set(split.group_ids(frame))) == 2


def test_no_group_is_on_both_sides_of_the_holdout_or_of_a_fold():
    rows = make_rows(600, seed=3)
    groups = split.group_ids(rows)

    is_test = split.holdout_mask(groups)

    assert not set(groups[is_test]) & set(groups[~is_test])
    assert is_test.mean() == pytest.approx(settings.TEST_SHARE, abs=0.03)
    np.testing.assert_array_equal(is_test, split.holdout_mask(groups))
    validations = split.folds(groups)
    assert sorted(np.concatenate(validations)) == list(range(len(rows)))
    for held in validations:
        assert not set(groups[held]) & set(np.delete(groups, held))


@pytest.mark.parametrize(
    "shared",
    [{"company_key": "x"}, {"content_md5": "y"}, {"title": "  KẾ   TOÁN, "}],
)
def test_training_drops_rows_linked_to_the_scored_side(shared):
    scored = make_rows(1, seed=4).assign(company_key="x", content_md5="y", title="kế toán")
    others = make_rows(2, seed=5)
    others = others.assign(salary=scored["salary"][0], low_million=scored["low_million"][0])
    linked = others.iloc[[0]].assign(**shared)

    kept = split.leak_free(pd.concat([linked, others.iloc[[1]]]), scored)

    assert list(kept["content_md5"]) == [others["content_md5"][1]]


def test_same_title_with_another_salary_is_not_a_copy():
    scored = make_rows(1, seed=4).assign(title="kế toán")
    other = make_rows(1, seed=5, first_id=1).assign(title="kế toán", salary=scored["salary"][0] + 1)

    assert len(split.leak_free(other, scored)) == 1


def test_titles_are_normalised_to_nfc():
    assert split.normalise_title("Lập trình viên") == split.normalise_title(
        "Lâ\u0323p tri\u0300nh viên"
    )
    assert split.normalise_title(None) == ""


# --- Titles -------------------------------------------------------------------


@pytest.mark.parametrize(
    "title",
    [
        "Kế toán lương 15-20 triệu",
        "Ke toan luong 15 - 20 trieu",
        "Dev (15tr-20tr)",
        "Dev upto $1,500",
        "Dev up to 2000 USD",
        "Designer 9M - 12M",
    ],
)
def test_quoted_salaries_are_found_and_removed(title):
    assert features.states_money(title)

    cleaned = features.clean_title(title)

    assert not any(character.isdigit() or character == "$" for character in cleaned)
    assert not {"triệu", "trieu", "tr", "usd"} & set(cleaned.split())


@pytest.mark.parametrize("title", ["Lập trình viên 3D", "Kỹ sư dữ liệu", "Senior Java", None])
def test_titles_without_money_are_not_flagged(title):
    assert not features.states_money(title)


def test_cleaning_keeps_the_words_of_the_job():
    assert features.clean_title("Trình Dược Viên 12 triệu") == "trình dược viên"


# --- Fitting sees only the training side --------------------------------------


@pytest.mark.parametrize("detailed", [False, True])
def test_cross_validation_never_fits_on_the_validation_fold(monkeypatch, detailed):
    rows = make_rows(300, seed=6)
    groups = split.group_ids(rows)
    seen: list[set] = []
    vocabularies: list[set] = []
    original = features.FeatureSpace.fit

    def spy(self, frame):
        seen.append(set(frame["id"]))
        fitted = original(self, frame)
        vocabularies.append(set(fitted.words.vocabulary_) if fitted.words else set())
        return fitted

    monkeypatch.setattr(features.FeatureSpace, "fit", spy)
    # Terms of a single posting would reveal whose titles the vocabulary was learned from.
    monkeypatch.setattr(settings, "TFIDF_MIN_DF", 1)
    validations = split.folds(groups)
    spec = models.Spec("ridge", (("alpha", 1.0),), detailed=detailed)

    selection.cross_validate(spec, rows, rows.iloc[:0], validations, YEARS)

    assert len(seen) == len(validations)
    for fitted_ids, held in zip(seen, validations, strict=True):
        assert not fitted_ids & set(rows["id"].iloc[held])
    assert all(vocabulary for vocabulary in vocabularies) is detailed


def test_vocabulary_holds_no_number_from_titles():
    rows = make_rows(100, seed=7)

    space = features.FeatureSpace(detailed=True, with_year=False, dense=False).fit(rows)

    assert space.words.vocabulary_
    assert not any(any(c.isdigit() for c in term) for term in space.words.vocabulary_)


def test_form_features_use_no_title_industry_or_level():
    rows = make_rows(100, seed=7)

    space = features.FeatureSpace(detailed=False, with_year=False, dense=False).fit(rows)

    assert space.words is None
    assert {name.split("=")[0] for name in space.table.feature_names_} == {
        "experience",
        "is_tech",
        "province",
        "role",
        "skill",
        "skill_count",
    }


def test_baselines_learn_medians_and_fall_back_for_small_cells():
    rows = pd.DataFrame(
        {
            "role": ["a"] * 20 + ["b"] * 5,
            "experience_band": ["x"] * 25,
            "salary": [10.0] * 20 + [50.0] * 5,
        }
    )
    asked = pd.DataFrame({"role": ["a", "b", "b"], "experience_band": ["x", "x", "z"]})

    assert list(models.cell_baseline(rows).predict(asked)) == [10.0, 10.0, 10.0]
    assert list(models.overall_baseline(rows).predict(asked)) == [10.0] * 3


# --- Choices and scoring ------------------------------------------------------


def _result(family: str, error: float) -> selection.CrossValidated:
    spec = models.Spec(family, (("alpha", 1.0),))
    return selection.CrossValidated(spec, (), (0, 0), error, 0, None, 0)


def test_boosting_must_be_clearly_better_than_ridge():
    ridge = _result("ridge", 10.0)

    assert selection.choose_family([ridge, _result("boosting", 9.9)]) is ridge
    assert selection.choose_family([ridge, _result("boosting", 9.0)]).spec.family == "boosting"
    assert selection.choose_option(ridge, [_result("ridge", 9.95)]) is ridge
    assert selection.choose_option(ridge, [_result("ridge", 9.0)]).mae == 9.0


@pytest.mark.parametrize("family", ["ridge", "boosting"])
def test_calibrated_intervals_cover_about_eighty_percent_of_new_rows(family):
    rng = np.random.default_rng(0)
    known, new = rng.normal(2.5, 0.3, 4000), rng.normal(2.5, 0.3, 4000)
    # Deliberately too narrow quantiles, as overfitted trees give them.
    predicted = tuple(np.full(4000, value) for value in (2.45, 2.5, 2.55))

    offsets = scoring.calibrate(family, known, predicted)
    low, middle, high = scoring.interval(family, predicted, offsets)

    assert scoring.coverage(np.exp(new), low, high) == pytest.approx(0.8, abs=0.02)
    assert (low <= middle).all() and (middle <= high).all()


def test_bootstrap_resamples_whole_groups(monkeypatch):
    monkeypatch.setattr(settings, "BOOTSTRAP_REPLICATES", 50)
    values = np.array([[1.0]] * 10 + [[3.0]] * 10)

    one_group = scoring.bootstrap_means(values, np.zeros(20))
    two_groups = scoring.bootstrap_means(values, np.repeat([0, 1], 10))

    assert scoring.interval_95(one_group[:, 0]) == (2.0, 2.0)
    assert scoring.interval_95(two_groups[:, 0]) == (1.0, 3.0)


def test_years_without_a_price_index_take_the_last_known():
    assert list(YEARS.index(np.array([2024, 2026]))) == [100.0, 103.0]
    assert YEARS.offset(np.array([2024]))[0] == pytest.approx(np.log(100 / 103))


@pytest.mark.parametrize("year_mode", settings.YEAR_MODES)
@pytest.mark.parametrize("family", ["ridge", "boosting"])
def test_every_year_mode_recovers_a_known_salary(family, year_mode, small_grid):
    rows = make_rows(600, seed=8)
    params = (("alpha", 1.0),) if family == "ridge" else tuple(settings.BOOSTING_PARAMS[0].items())

    model = models.fit(models.Spec(family, params, year_mode), rows, YEARS)
    middle = np.exp(model.predict(rows)[1])

    assert scoring.mae(rows["salary"].to_numpy(), middle) < 0.2 * rows["salary"].mean()


# --- The whole run ------------------------------------------------------------


def test_model_finds_the_known_effects_and_beats_the_baselines(trained):
    folder, metrics = trained
    model = predict.load_model(folder / "model")

    with_python = model.predict("Data Analyst", 3, "Hà Nội", ["Python"])
    without = model.predict("Data Analyst", 3, "Hà Nội", [])

    assert with_python.middle / without.middle == pytest.approx(PYTHON_EFFECT, rel=0.1)
    assert with_python.middle == pytest.approx(10 * 1.8 * PYTHON_EFFECT, rel=0.15)
    gate = metrics["web_gate"]
    assert gate["passed"] and gate["improvement"] > 0.3
    assert 0.7 < gate["coverage"] < 0.9


def test_run_writes_complete_results(trained):
    folder, metrics = trained
    results = folder / "results"

    written = json.loads((results / "model_metrics.json").read_text(encoding="utf-8"))
    candidates = pd.read_csv(results / "model_cv.csv")
    errors = pd.read_csv(results / "model_errors.csv")
    sensitivity = json.loads((results / "model_sensitivity.json").read_text(encoding="utf-8"))

    assert written["split"]["shared_between_train_and_test"] == {
        "company_key": 0,
        "content_md5": 0,
        "title_with_salary": 0,
    }
    assert written["data"]["titles_stating_money_share"] == 1.0
    assert candidates.groupby("version")["selected"].sum().to_dict() == {"form": 1, "full": 1}
    assert {"role", "experience_band", "source_group"} <= set(errors["dimension"])
    assert set(written["test"]) == set(report.subsets(make_rows(50, seed=9)))
    assert sensitivity["test_rows_removed"] == 0


def test_model_file_is_small_and_holds_no_title_vocabulary(trained):
    folder, metrics = trained
    model = predict.load_model(folder / "model")

    assert metrics["model_file_bytes"] < 20e6
    assert model.fitted.space.words is None


def test_training_again_gives_the_same_numbers_and_predictions(trained, tmp_path):
    folder, metrics = trained

    again = train.run(tmp_path / "results", tmp_path / "model", 100, make_data())

    assert again["test"] == metrics["test"]
    for name in ("model_metrics.json", "model_sensitivity.json", "model_cv.csv"):
        first = (folder / "results" / name).read_text(encoding="utf-8")
        second = (tmp_path / "results" / name).read_text(encoding="utf-8")
        if name == "model_metrics.json":
            first, second = (json.loads(text) for text in (first, second))
            first.pop("model_file_bytes"), second.pop("model_file_bytes")
        assert first == second
    profile = ("Data Engineer", 1, ["Đà Nẵng"], ["SQL", "Python"])
    assert predict.load_model(tmp_path / "model").predict(*profile) == predict.load_model(
        folder / "model"
    ).predict(*profile)


# --- Predicting ---------------------------------------------------------------


def test_empty_and_partial_profiles_work(trained):
    model = predict.load_model(trained[0] / "model")

    empty = model.predict()
    partial = model.predict(role="BI", skills="Spark")

    assert 0 < empty.low <= empty.middle <= empty.high
    assert empty.n_similar == 900 and empty.is_reportable
    assert partial.n_similar == 0 and not partial.is_reportable


def test_similar_postings_match_the_given_fields(trained):
    model = predict.load_model(trained[0] / "model")
    rows = make_data().rows
    expected = (
        (rows["role"] == "Khác")
        & (rows["experience_band"] == "1 năm")
        & rows["provinces"].map(lambda places: places[0][0] in ("Hà Nội", "Đà Nẵng"))
    ).sum()

    estimate = model.predict("Khác", 1.5, ["Hà Nội", "Đà Nẵng"])

    assert estimate.n_similar == expected


@pytest.mark.parametrize(
    "profile",
    [
        {"role": "Astronaut"},
        {"provinces": ["Paris"]},
        {"skills": ["Cooking"]},
        {"experience_years": -1},
        {"experience_years": float("nan")},
    ],
)
def test_strange_values_are_rejected(trained, profile):
    model = predict.load_model(trained[0] / "model")

    with pytest.raises(VnjobsError):
        model.predict(**profile)


@pytest.mark.parametrize(
    ("years", "band"),
    [
        (None, "Không rõ"),
        (0.5, "Không yêu cầu hoặc dưới 1 năm"),
        (1, "1 năm"),
        (2, "2 năm"),
        (4.9, "3-4 năm"),
        (5, "5 năm trở lên"),
    ],
)
def test_experience_bands_follow_the_warehouse(years, band):
    assert predict.experience_band(years) == band


def test_loading_checks_that_the_model_fits_this_library(trained, tmp_path):
    with pytest.raises(VnjobsError, match="vnjobs train"):
        predict.load_model(tmp_path)
    for name in (settings.MODEL_FILE, settings.MODEL_META_FILE):
        (tmp_path / name).write_bytes((trained[0] / "model" / name).read_bytes())
    meta = {"format": settings.MODEL_FORMAT, "scikit_learn": "0.0"}
    (tmp_path / settings.MODEL_META_FILE).write_text(json.dumps(meta), encoding="utf-8")

    with pytest.raises(VnjobsError, match="0.0"):
        predict.load_model(tmp_path)


def test_default_model_folder_follows_the_interim_folder(monkeypatch, tmp_path):
    monkeypatch.setenv(config.INTERIM_ENV_VAR, str(tmp_path))

    assert train.default_model_dir() == tmp_path / settings.MODEL_FOLDER
    with pytest.raises(VnjobsError, match="vnjobs train"):
        predict.load_model()


# --- Reading the warehouse ----------------------------------------------------


def test_too_few_salaries_is_a_clear_error(tmp_path):
    with pytest.raises(VnjobsError, match="at least"):
        train.run(tmp_path, tmp_path, salary_data=make_data(50))
    assert not list(tmp_path.iterdir())


def test_the_fixture_warehouse_loads_but_is_too_small(built_pipeline, monkeypatch, tmp_path):
    built_pipeline.use(monkeypatch)

    loaded = data.load()

    assert len(loaded.rows) and loaded.rows["is_tech"].all()
    assert not loaded.extra["is_tech"].any()
    assert loaded.roles and loaded.skills and "unknown" not in loaded.provinces
    assert any(loaded.rows["skills"]) and any(loaded.rows["provinces"])
    with pytest.raises(VnjobsError, match="at least"):
        train.run(tmp_path, tmp_path)


def test_missing_or_incomplete_warehouse_is_reported(tmp_path):
    with pytest.raises(VnjobsError, match="vnjobs build"):
        data.load(tmp_path / "absent.duckdb")
    duckdb.connect(str(tmp_path / "empty.duckdb")).close()
    with pytest.raises(VnjobsError, match="incomplete"):
        data.load(tmp_path / "empty.duckdb")
    (tmp_path / "broken.duckdb").write_text("not a database", encoding="utf-8")
    with pytest.raises(VnjobsError, match="cannot open"):
        data.load(tmp_path / "broken.duckdb")


def test_the_train_command_reports_a_missing_warehouse(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(config, "WORK_DIR", tmp_path / "work")
    monkeypatch.setenv(config.WAREHOUSE_ENV_VAR, str(tmp_path / "x.duckdb"))

    assert cli.main(["train"]) == 1
    assert "vnjobs train: error" in capsys.readouterr().err


def test_spec_replacement_keeps_the_version():
    spec = models.Spec("ridge", (("alpha", 1.0),), detailed=True)

    assert replace(spec, year_mode="feature").detailed


def test_skipping_the_interval_leaves_the_error_unchanged(small_grid):
    rows = make_rows(300, seed=10)
    validations = split.folds(split.group_ids(rows))
    spec = models.Spec("boosting", tuple(settings.BOOSTING_PARAMS[0].items()))

    quick = selection.cross_validate(spec, rows, rows.iloc[:0], validations, YEARS, interval=False)
    whole = selection.cross_validate(spec, rows, rows.iloc[:0], validations, YEARS)

    assert quick.mae == whole.mae
    assert quick.median_width is None and whole.median_width > 0


def test_a_chosen_boosting_option_still_gets_its_interval(monkeypatch, small_grid):
    rows = make_rows(300, seed=11)
    validations = split.folds(split.group_ids(rows))
    monkeypatch.setattr(selection, "choose_family", lambda results: results[-1])
    monkeypatch.setattr(selection, "choose_option", lambda default, others: others[0])

    chosen, table = selection.search(False, rows, rows.iloc[:0], validations, YEARS)

    assert chosen.spec.year_mode == "feature" and np.isfinite(chosen.offsets).all()
    assert sum(row["selected"] for row in table) == 1


# --- The model card -----------------------------------------------------------

CARD = config.PROJECT_ROOT / "docs" / "MODEL_CARD.md"


def _vietnamese(value: float, decimals: int) -> str:
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def _written(name: str):
    return json.loads((config.RESULTS_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _numbers(value) -> list[float]:
    if isinstance(value, dict):
        return [n for item in value.values() for n in _numbers(item)]
    if isinstance(value, list):
        return [n for item in value for n in _numbers(item)]
    return [float(value)] if isinstance(value, int | float) else []


def test_model_card_states_the_headline_results():
    card = CARD.read_text(encoding="utf-8")
    metrics = _written("model_metrics")
    overall = metrics["test"]["all_tech"]

    for name in (*report.MODELS, *report.BASELINES):
        assert _vietnamese(overall[name]["mae"], 2) in card, name
    for name in report.MODELS:
        assert _vietnamese(100 * overall[name]["coverage"], 1) + "%" in card, name
    for count in (metrics["data"]["tech_rows"], metrics["split"]["test_rows"]):
        assert _vietnamese(count, 0) in card
    verdict = "**ĐẠT**" if metrics["web_gate"]["passed"] else "**KHÔNG ĐẠT**"
    assert verdict in card


def test_every_decimal_number_of_the_model_card_is_in_the_result_files():
    values = _numbers(_written("model_metrics")) + _numbers(_written("model_sensitivity"))
    for name in ("model_cv", "model_errors"):
        table = pd.read_csv(config.RESULTS_DIR / f"{name}.csv")
        values += table.select_dtypes("number").stack().tolist()
    # The files keep four decimals, so a percentage may sit half a unit of the last one away.
    candidates = np.array(
        [abs(v) * scale for v in values for scale in (1, 100, 1e-6) if np.isfinite(v)]
    )
    stored = np.array(
        [0.5e-4 * scale for v in values for scale in (1, 100, 1e-6) if np.isfinite(v)]
    )

    stated = re.findall(r"(?<![\d.,])\d+,\d+", CARD.read_text(encoding="utf-8"))

    assert stated
    unsupported = []
    for text in stated:
        half = 0.5 * 10 ** -len(text.split(",")[1])
        if not (np.abs(candidates - float(text.replace(",", "."))) <= half + stored + 1e-12).any():
            unsupported.append(text)
    assert not unsupported
