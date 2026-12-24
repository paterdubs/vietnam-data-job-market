"""C1: what Data/AI postings are made of, and how much address tags move the place shares.

``python -m analysis.c_structure``
"""

import re
import unicodedata

import numpy as np
import pandas as pd

from analysis import c_common as cc
from analysis import common
from vnjobs import config
from vnjobs.normalize.location import parse_location

DIMENSIONS = ("role", "job_level", "industry_group", "experience_band", "province")


def _fold_title(name: str) -> str:
    plain = unicodedata.normalize("NFD", name.lower().replace("đ", "d"))
    return "".join(c for c in plain if not unicodedata.combining(c)).title()


def city_tag_pattern() -> re.Pattern[str]:
    """Province names written without diacritics, as one source wraps them around addresses."""
    seed = pd.read_csv(config.DBT_DIR / "seeds" / "province_map.csv", encoding="utf-8")
    names = {
        _fold_title(name)
        for name in seed["old_province"]
        # "Long An" is spelled the same either way, so it cannot be told apart from an address.
        if _fold_title(name) != name and "." not in name and "–" not in name
    } | {"Ba Ria Vung Tau", "Ho Chi Minh City"}
    alternatives = "|".join(sorted(map(re.escape, names), key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w| Highway)")


def without_city_tags(location: str, pattern: re.Pattern[str]) -> str:
    """Remove unaccented city names, only from text that otherwise uses diacritics."""
    text = unicodedata.normalize("NFC", location)
    return text if text.isascii() else pattern.sub(" ", text)


def weighted_places(places: pd.DataFrame, ids: pd.Series) -> pd.DataFrame:
    return places[places.id.isin(ids)]


def item_matrix(
    frame: pd.DataFrame, places: pd.DataFrame, dimension: str
) -> tuple[list[str], np.ndarray]:
    """Postings x items; a posting in n provinces counts 1/n in each."""
    if dimension == "province":
        found = weighted_places(places, frame["id"])
        table = found.pivot_table(
            index="id", columns="province", values="weight", aggfunc="sum", fill_value=0.0
        ).reindex(frame["id"], fill_value=0.0)
    else:
        table = pd.get_dummies(frame[dimension]).astype(float)
    return list(table.columns), table.to_numpy(dtype=float)


def pooled(names: list[str], matrix: np.ndarray) -> tuple[list[str], np.ndarray]:
    """Order items by size and put those under 30 postings into one row."""
    totals = matrix.sum(axis=0).round(6)
    order = sorted(range(len(names)), key=lambda i: (-totals[i], names[i]))
    large = [i for i in order if totals[i] >= common.MIN_N]
    small = [i for i in order if totals[i] < common.MIN_N]
    labels = [names[i] for i in large]
    columns = matrix[:, large]
    if small:
        labels.append(cc.POOLED)
        columns = np.column_stack([columns, matrix[:, small].sum(axis=1)])
    return labels, columns


def share_rows(postings: pd.DataFrame, places: pd.DataFrame, weights: np.ndarray) -> list[dict]:
    rows = []
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings)]
        for group, members in cc.groups_of(frame):
            for dimension in DIMENSIONS:
                if dimension == "role" and group != cc.ALL:
                    continue
                names, matrix = pooled(*item_matrix(members, places, dimension))
                for item, fields in zip(
                    names, cc.shares_of_flags(members, matrix, weights), strict=True
                ):
                    rows.append(
                        {
                            "scenario": scenario,
                            "group": group,
                            "dimension": dimension,
                            "item": item,
                            **fields,
                        }
                    )
    return rows


def place_sets(location: str | None) -> dict[str, float]:
    return {share.province: share.weight for share in parse_location(location)}


def tag_rows(locations: pd.DataFrame) -> list[dict]:
    """Province shares as parsed, and again after deleting the unaccented city names."""
    pattern = city_tag_pattern()
    rows = []
    for scope, frame in (
        ("all", locations),
        ("2025", locations[locations.year == 2025]),
        ("2026", locations[locations.year == 2026]),
    ):
        before = [place_sets(value) for value in frame["location"]]
        stripped = [
            None if value is None else without_city_tags(value, pattern)
            for value in frame["location"]
        ]
        after = [place_sets(value) for value in stripped]
        tagged = sum(
            value is not None and unicodedata.normalize("NFC", value) != other
            for value, other in zip(frame["location"], stripped, strict=True)
        )
        changed = sum(set(a) != set(b) for a, b in zip(before, after, strict=True))
        for province in ("Hà Nội", "TP. Hồ Chí Minh", "unknown"):
            rows.append(
                {
                    "years": scope,
                    "province": province,
                    "n": len(frame),
                    "n_with_tag": int(tagged),
                    "n_changed": int(changed),
                    "share": sum(p.get(province, 0.0) for p in before) / len(frame),
                    "share_without_tags": sum(p.get(province, 0.0) for p in after) / len(frame),
                }
            )
    return rows


def load_locations() -> pd.DataFrame:
    with common.connect() as connection:
        frame = connection.execute(
            """
            select facts.year, staged.location
            from fact_postings as facts
            inner join stg_postings as staged on facts.id = staged.id
            where facts.in_current_scope and facts.is_data_ai
            order by facts.id
            """
        ).df()
    return frame.astype(object).where(frame.notna(), None)


def company_rows(postings: pd.DataFrame) -> list[dict]:
    """How concentrated the postings are, without naming any company."""
    rows = []
    for scenario, keep in cc.SCENARIOS.items():
        frame = postings[keep(postings)]
        sizes = frame.groupby("cluster").size().sort_values(ascending=False)
        rows.append(
            {
                "scenario": scenario,
                "n": len(frame),
                "n_companies": len(sizes),
                "n_with_requirements": int(frame.has_requirements.sum()),
                "n_with_salary": int(frame.has_comparable_salary.sum()),
                "n_entry_level": int(frame.is_entry_level.sum()),
                "largest_company_share": float(sizes.iloc[0] / len(frame)),
                "top10_company_share": float(sizes.iloc[:10].sum() / len(frame)),
            }
        )
    return rows


def main() -> None:
    out = config.RESULTS_DIR
    postings, _, places = cc.load()
    weights = cc.resamples(postings)
    common.write_csv(out / "c_structure_scenarios.csv", company_rows(postings))
    common.write_csv(out / "c_structure_shares.csv", share_rows(postings, places, weights))
    common.write_csv(out / "c_structure_city_tags.csv", tag_rows(load_locations()))
    print(f"wrote c_structure_* to {out}")


if __name__ == "__main__":
    main()
