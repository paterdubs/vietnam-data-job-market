"""Which skills to learn next, simulated on job postings.

A posting *fits* a user who has at least ``threshold`` of the hard skills it mentions; only
postings mentioning ``min_skills`` or more are considered. The roadmap is a greedy path: each
step is the best single skill given the ones held and those of the earlier steps, so the order
matters and the counts add up along the path. It is a count over advertisements, not a chance of
being hired.

A step is chosen by one of two rankings, depending on how much the best skill would open:

* at least ``min_gain_share`` of the postings considered: most postings that start to fit
  (``new_matches``), then progress, mentions and name;
* less than that: progress, then mentions and name. A handful of postings would otherwise decide
  the step, so ``new_matches`` is left out of the ranking.

Progress: every posting still not fitting that mentions the skill adds one over the number of
skills it is short of, so a posting one skill short counts more than one three short. Names are
compared alphabetically. A ``min_gain_share`` of 0 always ranks by ``new_matches`` first.

Inputs are plain tables, so that they can come from an exported file:

* ``postings``: one row per posting with ``role``, ``is_entry_level`` (bool) and ``skills`` (list
  of names). Pass only the postings to describe; this module does not filter by year.
* ``catalog``: one row per skill with ``skill`` and ``is_generic``.

Generic skills are too broad to be learned as such. By default they are ignored altogether, also
in the share of a posting's skills that the user has.

Results hold codes, not sentences; the interface writes the text.
"""

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
import pandas as pd

ROLES = (
    "Data Analyst",
    "BI",
    "Data Engineer",
    "Data Scientist",
    "AI/ML Engineer",
    "Database Administrator",
)
THRESHOLD = 0.6
MIN_SKILLS = 3
MIN_POSTINGS = 30
STEPS = 3
# Share of the postings considered that the best skill must open for the openings to decide.
MIN_GAIN_SHARE = 0.05

# Status of a roadmap.
OK = "ok"
TOO_FEW_POSTINGS = "too_few_postings"
NOTHING_TO_ADD = "nothing_to_add"  # no skill brings any posting closer

# Why a step was chosen.
NEW_MATCHES = "new_matches"
PROGRESS = "progress"

_EPSILON = 1e-9  # 0.7 * 10 is 7.000000000000001, which must not require 8 skills


@dataclass(frozen=True)
class Step:
    skill: str
    new_matches: int  # postings that start to fit at this step
    matches_after: int  # postings fitting once this and the earlier steps are learned
    mentions: int  # postings considered that mention the skill
    basis: str  # NEW_MATCHES or PROGRESS


@dataclass(frozen=True)
class Roadmap:
    status: str
    n_postings: int  # postings considered
    n_matched: int | None  # of those, fitting now; None when there are too few to say
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Problem:
    """Postings and skills as arrays."""

    matrix: np.ndarray  # postings x skills, True where mentioned
    names: tuple[str, ...]  # columns of the matrix, sorted
    suggestible: np.ndarray  # per skill, False for generic ones
    rows: np.ndarray  # positions of the postings in the input table


def required_counts(totals: np.ndarray, threshold: float) -> np.ndarray:
    """Skills needed to fit postings mentioning ``totals`` skills."""
    if not 0 < threshold <= 1:
        raise ValueError(f"threshold must be in (0, 1], got {threshold}")
    return np.ceil(threshold * totals - _EPSILON).astype(int)


def build_problem(
    postings: pd.DataFrame,
    catalog: pd.DataFrame,
    role: str | None = None,
    entry_only: bool = False,
    min_skills: int = MIN_SKILLS,
    count_generic: bool = False,
) -> Problem:
    """Select the postings considered; ``role`` None means every Data/AI role."""
    _check_columns(postings, ("role", "is_entry_level", "skills"), "postings")
    _check_columns(catalog, ("skill", "is_generic"), "catalog")
    if role is not None and role not in ROLES:
        raise ValueError(f"unknown role {role!r}; expected one of {', '.join(ROLES)}")
    if min_skills < 1:
        raise ValueError(f"min_skills must be at least 1, got {min_skills}")

    generic = dict(zip(catalog["skill"], catalog["is_generic"].astype(bool), strict=True))
    names = tuple(sorted(skill for skill in generic if count_generic or not generic[skill]))
    column = {name: index for index, name in enumerate(names)}

    selected = np.ones(len(postings), dtype=bool)
    if role is not None:
        selected &= (postings["role"] == role).to_numpy()
    if entry_only:
        selected &= postings["is_entry_level"].to_numpy(dtype=bool)
    rows = np.flatnonzero(selected)

    matrix = np.zeros((len(rows), len(names)), dtype=bool)
    lists = postings["skills"].to_numpy()
    for row, position in enumerate(rows):
        for skill in lists[position]:
            if skill not in generic:
                raise ValueError(f"posting skill {skill!r} is not in the catalog")
            if skill in column:
                matrix[row, column[skill]] = True
    kept = matrix.sum(axis=1) >= min_skills
    suggestible = np.array([not generic[name] for name in names], dtype=bool)
    return Problem(matrix[kept], names, suggestible, rows[kept])


def held_mask(problem: Problem, catalog: pd.DataFrame, held: Iterable[str]) -> np.ndarray:
    """Which columns the user has. Known skills that are not counted are accepted and ignored."""
    if isinstance(held, str):
        raise TypeError("held must be a collection of skill names, not one string")
    held = set(held)
    unknown = held - set(catalog["skill"])
    if unknown:
        raise ValueError(f"skills not in the catalog: {', '.join(sorted(map(repr, unknown)))}")
    return np.array([name in held for name in problem.names], dtype=bool)


def contributions(
    matrix: np.ndarray, have: np.ndarray, required: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """What each posting adds to each skill's new matches, progress and mentions.

    Summing over postings, possibly with resampling weights, gives the ranking criteria.
    Skills already held are zero in the first two.
    """
    short = required - (matrix & have).sum(axis=1)
    missing = matrix & ~have
    gain = missing & (short == 1)[:, None]
    closeness = np.zeros(len(short))
    np.divide(1.0, short, out=closeness, where=short > 0)
    return gain.astype(float), missing * closeness[:, None], matrix.astype(float)


def best_skill(
    gain: np.ndarray,
    progress: np.ndarray,
    mentions: np.ndarray,
    candidates: np.ndarray,
    min_gain: float,
) -> tuple[int, str] | None:
    """Best candidate column from per-skill totals and why, or None if none helps.

    ``min_gain`` is the number of postings the best candidate must open for openings to decide.
    """
    useful = np.flatnonzero(candidates & ((gain > 0) | (progress > 0)))
    if not len(useful):
        return None
    largest = gain[useful].max()
    basis = NEW_MATCHES if largest > 0 and largest >= min_gain - _EPSILON else PROGRESS
    # lexsort takes the most significant key last. Rounding makes equal sums of fractions tie.
    keys = [useful, -mentions[useful], -np.round(progress[useful], 9)]
    if basis == NEW_MATCHES:
        keys.append(-gain[useful])
    return int(useful[np.lexsort(keys)[0]]), basis


def greedy_path(
    problem: Problem,
    have: np.ndarray,
    required: np.ndarray,
    weights: np.ndarray | None = None,
    steps: int = STEPS,
    min_gain_share: float = MIN_GAIN_SHARE,
) -> list[Step]:
    """Up to ``steps`` skills, each the best one after those before it."""
    if not 0 <= min_gain_share <= 1:
        raise ValueError(f"min_gain_share must be in [0, 1], got {min_gain_share}")
    weights = np.ones(len(problem.matrix)) if weights is None else weights
    min_gain = min_gain_share * weights.sum()
    have = have.copy()
    path: list[Step] = []
    for _ in range(steps):
        gain, progress, mentions = (
            weights @ part for part in contributions(problem.matrix, have, required)
        )
        best = best_skill(gain, progress, mentions, problem.suggestible & ~have, min_gain)
        if best is None:
            break
        chosen, basis = best
        have[chosen] = True
        path.append(
            Step(
                skill=problem.names[chosen],
                new_matches=int(gain[chosen]),
                matches_after=matches(problem.matrix, have, required, weights),
                mentions=int(mentions[chosen]),
                basis=basis,
            )
        )
    return path


def matches(
    matrix: np.ndarray, have: np.ndarray, required: np.ndarray, weights: np.ndarray | None = None
) -> int:
    """Postings that fit."""
    fits = (matrix & have).sum(axis=1) >= required
    return int(fits.sum() if weights is None else weights @ fits)


def recommend(
    postings: pd.DataFrame,
    catalog: pd.DataFrame,
    held: Iterable[str],
    role: str | None = None,
    entry_only: bool = False,
    *,
    threshold: float = THRESHOLD,
    min_skills: int = MIN_SKILLS,
    count_generic: bool = False,
    min_gain_share: float = MIN_GAIN_SHARE,
) -> Roadmap:
    """How many postings fit now, and the next skills to learn."""
    problem = build_problem(postings, catalog, role, entry_only, min_skills, count_generic)
    have = held_mask(problem, catalog, held)
    required = required_counts(problem.matrix.sum(axis=1), threshold)
    n = len(problem.matrix)
    if n < MIN_POSTINGS:
        return Roadmap(TOO_FEW_POSTINGS, n, None, ())
    path = greedy_path(problem, have, required, min_gain_share=min_gain_share)
    status = OK if path else NOTHING_TO_ADD
    return Roadmap(status, n, matches(problem.matrix, have, required), tuple(path))


def _check_columns(table: pd.DataFrame, columns: tuple[str, ...], name: str) -> None:
    missing = [column for column in columns if column not in table.columns]
    if missing:
        raise ValueError(f"{name} table lacks columns: {', '.join(missing)}")
