"""Read the salary rows from the warehouse, read-only."""

from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from vnjobs import VnjobsError, config
from vnjobs.salary_model import settings

_ROWS = """
select
    f.id, f.year, f.source_group, f.is_tech, f.is_data_ai, f.role, f.experience_band,
    f.industry_group, f.job_level, f.company_key, k.content_md5, s.job_title as title,
    f.monthly_salary_million_vnd as salary,
    f.salary_min * (case f.salary_currency when 'USD' then $usd else 1 end) / 1e6
        as low_million,
    f.salary_max / nullif(f.salary_min, 0) as range_ratio
from fact_postings as f
inner join stg_posting_keys as k using (id)
inner join stg_postings as s using (id)
where f.has_comparable_salary
"""
_TECH = _ROWS + " and f.is_tech order by f.id"
# Hashing the id gives a sample that does not depend on the order of the table.
_EXTRA = _ROWS + " and not f.is_tech order by md5(f.id::varchar || $seed), f.id limit $limit"


@dataclass(frozen=True)
class SalaryData:
    """``rows`` are technology postings, ``extra`` a sample of the other postings."""

    rows: pd.DataFrame
    extra: pd.DataFrame
    price_index: dict[int, float]
    roles: tuple[str, ...]
    provinces: tuple[str, ...]
    skills: tuple[str, ...]


def _connect(warehouse: Path) -> duckdb.DuckDBPyConnection:
    if not warehouse.is_file():
        raise VnjobsError(f"{warehouse} is missing, run `vnjobs build` to create it")
    limits = {"memory_limit": config.DUCKDB_MEMORY_LIMIT, "threads": config.DUCKDB_THREADS}
    try:
        return duckdb.connect(str(warehouse), read_only=True, config=limits)
    except duckdb.Error as error:
        raise VnjobsError(f"cannot open {warehouse}: {error}") from error


def _attach_bridges(connection, frame: pd.DataFrame) -> pd.DataFrame:
    """Add the tuples of skills and of (province, weight) of every posting."""
    connection.register("wanted", frame[["id"]])
    skills = connection.execute(
        "select id, list(skill order by skill) from bridge_posting_skill "
        "semi join wanted using (id) group by id"
    ).fetchall()
    places = connection.execute(
        "select id, list(province order by province), list(weight order by province) "
        "from bridge_posting_province semi join wanted using (id) group by id"
    ).fetchall()
    connection.unregister("wanted")
    by_skill = {key: tuple(names) for key, names in skills}
    by_place = {key: tuple(zip(names, weights, strict=True)) for key, names, weights in places}
    return frame.assign(
        skills=[by_skill.get(key, ()) for key in frame["id"]],
        provinces=[by_place.get(key, ()) for key in frame["id"]],
    )


def _names(connection, table: str, column: str) -> tuple[str, ...]:
    query = f"select {column} from {table} order by {column}"
    return tuple(row[0] for row in connection.execute(query).fetchall())


def load(warehouse: Path | None = None) -> SalaryData:
    """Load the comparable salaries and the value lists the predictor accepts."""
    usd = {"usd": config.USD_TO_VND}
    with _connect(warehouse or config.warehouse_path()) as connection:
        try:
            rows = connection.execute(_TECH, usd).df()
            sample = {**usd, "seed": str(settings.SEED), "limit": settings.EXTRA_ROWS}
            extra = connection.execute(_EXTRA, sample).df()
            years = connection.execute(
                "select year, price_index from dim_year where price_index is not null"
            ).fetchall()
            return SalaryData(
                rows=_attach_bridges(connection, rows),
                extra=_attach_bridges(connection, extra),
                price_index={int(year): float(value) for year, value in years},
                roles=_names(connection, "dim_role", "role"),
                provinces=tuple(
                    name
                    for name in _names(connection, "dim_province", "province")
                    if name != settings.UNKNOWN_PROVINCE
                ),
                skills=_names(connection, "dim_skill", "skill"),
            )
        except duckdb.CatalogException as error:
            raise VnjobsError(
                f"the warehouse is incomplete, run `vnjobs build`: {error}"
            ) from error
