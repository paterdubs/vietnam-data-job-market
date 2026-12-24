"""Estimate the salary range of a web form profile with the trained model."""

import json
import math
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import joblib
import pandas as pd
import sklearn

from vnjobs import VnjobsError
from vnjobs.salary_model import scoring, settings
from vnjobs.salary_model.models import FittedModel

_MAX_YEARS = 50.0


@dataclass(frozen=True)
class Estimate:
    """Million VND per month. ``n_similar`` counts postings in the data with the same role,
    experience band and (any of the) provinces; a field left empty does not restrict it."""

    low: float
    middle: float
    high: float
    n_similar: int
    is_reportable: bool


def experience_band(years: float | None) -> str:
    """The bands of ``fact_postings``."""
    if years is None:
        return settings.UNKNOWN_BAND
    if years < 1:
        return "Không yêu cầu hoặc dưới 1 năm"
    if years < 2:
        return "1 năm"
    if years < 3:
        return "2 năm"
    return "3-4 năm" if years < 5 else "5 năm trở lên"


def similar_counts(rows: pd.DataFrame) -> Counter:
    """Posting counts by role, band and set of provinces: aggregates only."""
    counts: Counter = Counter()
    for role, band, places in zip(
        rows["role"], rows["experience_band"], rows["provinces"], strict=True
    ):
        names = frozenset(n for n, _ in places if n != settings.UNKNOWN_PROVINCE)
        counts[(role, band, names)] += 1
    return counts


def _names(value: str | Iterable[str] | None) -> tuple[str, ...]:
    if value is None:
        return ()
    items = (value,) if isinstance(value, str) else tuple(value)
    return tuple(dict.fromkeys(items))


def _check_known(field: str, values: Iterable[str], allowed: tuple[str, ...]) -> None:
    unknown = [value for value in values if value not in allowed]
    if unknown:
        given, expected = ", ".join(map(repr, unknown)), ", ".join(allowed)
        raise VnjobsError(f"unknown {field}: {given}; expected one of {expected}")


@dataclass(frozen=True)
class SalaryModel:
    """The form version of the model: no title and no vocabulary taken from postings."""

    fitted: FittedModel
    offsets: tuple[float, float]
    roles: tuple[str, ...]
    provinces: tuple[str, ...]
    skills: tuple[str, ...]
    similar: Counter

    def predict(
        self,
        role: str | None = None,
        experience_years: float | None = None,
        provinces: str | Iterable[str] | None = None,
        skills: str | Iterable[str] | None = None,
    ) -> Estimate:
        """Every field is optional; a value outside the lists of the warehouse is an error."""
        places, known = _names(provinces), _names(skills)
        _check_known("role", () if role is None else (role,), self.roles)
        _check_known("province", places, self.provinces)
        _check_known("skill", known, self.skills)
        if experience_years is not None and not (
            math.isfinite(experience_years) and 0 <= experience_years <= _MAX_YEARS
        ):
            raise VnjobsError(f"experience_years must be between 0 and {_MAX_YEARS:g}")
        band = experience_band(experience_years)
        profile = pd.DataFrame(
            {
                "year": [self.fitted.years.reference_year],
                "role": [role],
                "is_tech": [True],
                "experience_band": [band],
                "provinces": [tuple((name, 1 / len(places)) for name in places)],
                "skills": [tuple(sorted(known))],
            }
        )
        low, middle, high = scoring.interval(
            self.fitted.spec.family, self.fitted.predict(profile), self.offsets
        )
        count = sum(
            n
            for (other_role, other_band, names), n in self.similar.items()
            if (role is None or other_role == role)
            and (experience_years is None or other_band == band)
            and (not places or names.intersection(places))
        )
        return Estimate(
            float(low[0]),
            float(middle[0]),
            float(high[0]),
            count,
            count >= settings.MIN_CONCLUSIVE,
        )


def load_model(model_dir: Path | None = None) -> SalaryModel:
    """Load the model ``vnjobs train`` wrote. It is a pickle: load only a file built here."""
    if model_dir is None:
        from vnjobs.salary_model.train import default_model_dir

        model_dir = default_model_dir()
    path, meta_path = model_dir / settings.MODEL_FILE, model_dir / settings.MODEL_META_FILE
    if not path.is_file() or not meta_path.is_file():
        raise VnjobsError(f"no salary model in {model_dir}, run `vnjobs train`")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    expected = {"format": settings.MODEL_FORMAT, "scikit_learn": sklearn.__version__}
    if meta != expected:
        raise VnjobsError(
            f"the salary model was saved with {meta}, this is {expected}; run `vnjobs train`"
        )
    return joblib.load(path)
