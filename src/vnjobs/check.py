"""``vnjobs check``: compare a built warehouse with the control numbers and with itself.

dbt tests each model while building it. These checks look at what a build cannot see afterwards:
the source files, the Parquet tables and the warehouse still belonging together, and the stored
values still being what the current code gives. Every check runs and prints one line before a
failure is raised. Only counts, names of tables and columns, and checksums are printed.

Not re-derived from the current code: skills, provinces, entry level, and the roles of titles
that are no technology candidate. Reading the text or every distinct value again takes too long;
these are compared with the Parquet tables only.
"""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pyarrow as pa
import yaml

from vnjobs import VnjobsError, config, enrich, ingest
from vnjobs.normalize import experience, salary
from vnjobs.roles import classify


@dataclass(frozen=True)
class Controls:
    """What the data must reproduce. ``checksums`` maps source file names to SHA-256."""

    by_year: Mapping[int, config.YearControl]
    vietjobs_rows: int
    vietjobs_duplicate_rows: int
    checksums: Mapping[str, str]


def real_controls() -> Controls:
    """The control numbers of the pinned source files."""
    files = (config.POSTINGS_FILE, config.VIETJOBS_FILE)
    return Controls(
        by_year=config.POSTINGS_BY_YEAR,
        vietjobs_rows=config.VIETJOBS_FILE.rows,
        vietjobs_duplicate_rows=config.VIETJOBS_DUPLICATE_ROWS,
        checksums={source.filename: source.sha256 for source in files},
    )


@dataclass(frozen=True)
class Result:
    name: str
    expected: object
    actual: object
    status: str  # "ok", "warn" or "FAIL"

    def line(self) -> str:
        return f"check: {self.status:<4} {self.name}: expected {self.expected}, got {self.actual}"


def _compare(name: str, expected: object, actual: object) -> Result:
    return Result(name, expected, actual, "ok" if expected == actual else "FAIL")


def _no_rows(connection: duckdb.DuckDBPyConnection, name: str, query: str) -> Result:
    """A check that passes when ``query`` finds nothing."""
    count = connection.execute(f"select count(*) from ({query})").fetchall()[0][0]
    return _compare(name, 0, count)


Check = Callable[[duckdb.DuckDBPyConnection, Controls], Iterator[Result]]

# --- Tables ------------------------------------------------------------------

_STAGING_TABLES = ("stg_posting_keys", "stg_postings", "stg_tech_text")
_PARQUET_TABLES = (
    enrich.POSTING_TABLE,
    enrich.PROVINCE_TABLE,
    enrich.SKILL_TABLE,
    enrich.SKILL_DIMENSION_TABLE,
)
# Posting text, titles, addresses and company names never leave the staging layer.
_PRIVATE_COLUMNS = frozenset(
    {"job_title", "company_name", "location", "job_description", "requirements", "benefits"}
)


def _declared_marts() -> dict[str, list[str]]:
    """The columns of every mart, as the dbt project documents them."""
    path = config.DBT_DIR / "models" / "marts" / "marts.yml"
    models = yaml.safe_load(path.read_text(encoding="utf-8"))["models"]
    return {m["name"]: [c["name"] for c in m["columns"]] for m in models}


def _columns(connection: duckdb.DuckDBPyConnection) -> dict[str, list[str]]:
    query = """
        select table_name, column_name from information_schema.columns
        where table_catalog = current_database() and table_schema = 'main'
        order by table_name, ordinal_position
    """
    found: dict[str, list[str]] = {}
    for table, column in connection.execute(query).fetchall():
        found.setdefault(table, []).append(column)
    return found


def _missing_tables(connection: duckdb.DuckDBPyConnection) -> list[str]:
    present = _columns(connection)
    return [t for t in (*_STAGING_TABLES, *_declared_marts()) if t not in present]


def _check_tables(connection, controls) -> Iterator[Result]:
    missing = ", ".join(_missing_tables(connection))
    yield _compare("required tables missing", "none", missing or "none")


def _check_columns(connection, controls) -> Iterator[Result]:
    present = _columns(connection)
    declared = _declared_marts()
    differing = sorted(
        f"{table}.{column}"
        for table, columns in declared.items()
        if table in present
        for column in set(columns) ^ set(present[table])
    )
    yield _compare("mart columns unlike the dbt project", "none", ", ".join(differing) or "none")

    published = {t: present.get(t, []) for t in declared}
    for name in _PARQUET_TABLES:
        path = str(enrich.output_dir() / f"{name}.parquet")
        described = connection.execute("describe select * from read_parquet(?)", [path])
        published[f"{name}.parquet"] = [row[0] for row in described.fetchall()]
    private = sorted(
        f"{table}.{column}"
        for table, columns in published.items()
        for column in _PRIVATE_COLUMNS.intersection(columns)
    )
    private += sorted(
        f"stg_postings.{column}"
        for column in set(present.get("stg_postings", []))
        & {"company_name", "job_description", "requirements", "benefits"}
    )
    yield _compare("text or company columns", "none", ", ".join(private) or "none")

    # company_key is the only free-valued string the marts keep, and only as a hash.
    yield _no_rows(
        connection,
        "company_key values that are not hashes",
        "select 1 from fact_postings where not regexp_full_match(company_key, '[0-9a-f]{32}')",
    )


# --- Source files ------------------------------------------------------------


def _check_checksums(connection, controls: Controls) -> Iterator[Result]:
    for filename, expected in controls.checksums.items():
        path = config.raw_dir() / filename
        if not path.is_file():
            yield Result(f"SHA-256 of {filename}", expected[:12], "file missing", "FAIL")
            continue
        actual = ingest._sha256(path)
        status = "ok" if actual == expected else "warn"
        yield Result(f"SHA-256 of {filename}", expected[:12], actual[:12], status)


def _check_vietjobs(connection, controls: Controls) -> Iterator[Result]:
    path = config.raw_dir() / config.VIETJOBS_FILE.filename
    # The query of the download check, so that both count repeats the same way.
    rows, duplicates = connection.execute(ingest._VIETJOBS_COUNT_QUERY, [str(path)]).fetchone()
    yield _compare("VietJobs rows", controls.vietjobs_rows, rows)
    yield _compare("VietJobs duplicate rows", controls.vietjobs_duplicate_rows, duplicates)


def _check_raw_years(connection, controls: Controls) -> Iterator[Result]:
    path = str(config.raw_dir() / config.POSTINGS_FILE.filename)
    query = "select year, count(*) from read_parquet(?) group by year order by year"
    actual = dict(connection.execute(query, [path]).fetchall())
    expected = {year: c.raw for year, c in controls.by_year.items()}
    yield _compare("raw file rows by year", _by_year(expected), _by_year(actual))


def _by_year(counts: Mapping[int, int]) -> str:
    return " ".join(f"{year}={counts[year]}" for year in sorted(counts))


# --- Control numbers ---------------------------------------------------------

_YEAR_COUNTS_QUERY = """
with raw_rows as (
    select
        year,
        count(*) as raw_n,
        count(*) filter (where source_group = 'A') as group_a,
        count(*) filter (where source_group = 'B') as group_b,
        count(*) filter (where source_group = 'C') as group_c
    from stg_posting_keys
    group by year
),

kept as (
    select year, count(*) as deduplicated, sum(repost_count) as represented
    from fact_postings
    group by year
)

select year, raw_n, deduplicated, group_a, group_b, group_c, represented
from raw_rows
full join kept using (year)
order by year
"""


def _counts_text(counts: config.YearControl) -> str:
    return (
        f"raw={counts.raw} dedup={counts.deduplicated} "
        f"A={counts.group_a} B={counts.group_b} C={counts.group_c}"
    )


def _check_control_numbers(connection, controls: Controls) -> Iterator[Result]:
    rows = connection.execute(_YEAR_COUNTS_QUERY).fetchall()
    found = {row[0]: config.YearControl(*(value or 0 for value in row[1:6])) for row in rows}
    empty = config.YearControl(0, 0, 0, 0, 0)
    for year in sorted(set(controls.by_year) | set(found)):
        yield _compare(
            f"postings {year}",
            _counts_text(controls.by_year.get(year, empty)),
            _counts_text(found.get(year, empty)),
        )

    def total(counts: Mapping[int, config.YearControl]) -> str:
        fields = ("raw", "deduplicated", "group_a", "group_b", "group_c")
        sums = (sum(getattr(c, field) for c in counts.values()) for field in fields)
        return _counts_text(config.YearControl(*sums))

    yield _compare("postings total", total(controls.by_year), total(found))
    expected_raw = sum(c.raw for c in controls.by_year.values())
    represented = sum(row[6] or 0 for row in rows)
    yield _compare("raw postings behind fact_postings", expected_raw, represented)


# --- One build across its steps ----------------------------------------------


def _id_difference(left: str, right: str) -> str:
    """Ids found on one side only, or repeated on either side."""
    return f"""
        select id from (select id, count(*) as n from {left} group by id) as l
        full join (select id, count(*) as n from {right} group by id) as r using (id)
        where l.n is distinct from 1 or r.n is distinct from 1
    """


def _parquet(name: str) -> str:
    path = str(enrich.output_dir() / f"{name}.parquet").replace("'", "''")
    return f"read_parquet('{path}')"


def _row_difference(left: str, right: str, columns: str) -> str:
    return f"""
        (select {columns} from {left} except all select {columns} from {right})
        union all
        (select {columns} from {right} except all select {columns} from {left})
    """


_ENRICHED_COLUMNS = {
    "role": "role",
    "experience_status": "experience_status",
    "experience_min": "experience_min",
    "experience_max": "experience_max",
    "salary_status": "salary_status",
    "salary_min": "salary_min",
    "salary_max": "salary_max",
    "salary_currency": "salary_currency",
    "salary_period": "salary_period",
    "is_one_sided": "is_one_sided",
    "monthly_million_vnd": "monthly_salary_million_vnd",
    "is_tech": "is_tech",
    "is_entry_level": "is_entry_level",
    "entry_from_experience": "entry_from_experience",
    "entry_from_title": "entry_from_title",
    "entry_from_job_type": "entry_from_job_type",
    "entry_from_text": "entry_from_text",
}


def _check_same_ids(connection, controls) -> Iterator[Result]:
    enriched = _parquet(enrich.POSTING_TABLE)
    yield _no_rows(
        connection,
        "ids differing between stg_postings and fact_postings",
        _id_difference("stg_postings", "fact_postings"),
    )
    yield _no_rows(
        connection,
        "ids differing between the enrichment Parquet and fact_postings",
        _id_difference(enriched, "fact_postings"),
    )


def _check_marts_follow_parquet(connection, controls) -> Iterator[Result]:
    differs = " or ".join(
        f"enriched.{source} is distinct from fact.{target}"
        for source, target in _ENRICHED_COLUMNS.items()
    )
    yield _no_rows(
        connection,
        "fact_postings rows unlike the enrichment Parquet",
        f"""select 1 from {_parquet(enrich.POSTING_TABLE)} as enriched
        inner join fact_postings as fact using (id) where {differs}""",
    )
    for table, name, columns in (
        ("bridge_posting_province", enrich.PROVINCE_TABLE, "id, province, weight, old_provinces"),
        ("bridge_posting_skill", enrich.SKILL_TABLE, "id, skill, in_description, in_requirements"),
        ("dim_skill", enrich.SKILL_DIMENSION_TABLE, "skill, skill_group, is_generic"),
    ):
        yield _no_rows(
            connection,
            f"{table} rows unlike {name}.parquet",
            _row_difference(table, _parquet(name), columns),
        )


def _check_marts_follow_staging(connection, controls) -> Iterator[Result]:
    yield _no_rows(
        connection,
        "fact_postings year, source group or reposts unlike staging",
        """select 1 from fact_postings as fact
        inner join stg_postings as staged using (id)
        inner join stg_posting_keys as keys using (id)
        where fact.year is distinct from keys.year
            or fact.source_group is distinct from keys.source_group
            or fact.repost_count is distinct from staged.repost_count""",
    )
    yield _no_rows(
        connection,
        "mart_trend total unlike fact_postings",
        """select 1
        where (select count(*) from fact_postings) is distinct from (
            select sum(n) from mart_trend
            where source_group = 'all' and role_level = 'all_postings'
        )""",
    )


def _check_definitions(connection, controls) -> Iterator[Result]:
    definitions = {
        "in_trend_scope": "source_group = 'A' and year between 2022 and 2025",
        "in_current_scope": "year between 2025 and 2026",
        "is_data_ai": "role <> 'Khác'",
        "is_tech": "is_it_industry or role <> 'Khác'",
    }
    for flag, definition in definitions.items():
        yield _no_rows(
            connection,
            f"{flag} rows breaking its definition",
            f"select 1 from fact_postings where {flag} is distinct from ({definition})",
        )
    yield _no_rows(
        connection,
        "postings whose province weights do not add up to 1",
        """select 1 from fact_postings as fact
        left join (
            select id, sum(weight) as total from bridge_posting_province group by id
        ) as weights using (id)
        where weights.total is null or abs(weights.total - 1) > 1e-9""",
    )


# --- Stored values against the current code -----------------------------------


def _distinct(connection, query: str) -> list[str | None]:
    return [row[0] for row in connection.execute(query).fetchall()]


def _register(connection, name: str, columns: list[tuple], rows: list[tuple]) -> None:
    schema = pa.schema(columns)
    records = [dict(zip(schema.names, row, strict=True)) for row in rows]
    connection.register(name, pa.Table.from_pylist(records, schema=schema))


def _check_salaries(connection, controls) -> Iterator[Result]:
    rows = []
    for value in _distinct(connection, "select distinct salary from stg_postings"):
        parsed = salary.parse_salary(value)
        rows.append(
            (
                value,
                str(parsed.status),
                parsed.min,
                parsed.max,
                salary.monthly_million_vnd(parsed, config.USD_TO_VND),
            )
        )
    columns = [
        ("salary", pa.string()),
        ("status", pa.string()),
        ("low", pa.int64()),
        ("high", pa.int64()),
        ("monthly", pa.float64()),
    ]
    _register(connection, "current_salary", columns, rows)
    yield _no_rows(
        connection,
        "salaries unlike the current parser",
        """select 1 from fact_postings as fact
        inner join stg_postings as staged using (id)
        inner join current_salary as parsed on staged.salary is not distinct from parsed.salary
        where fact.salary_status is distinct from parsed.status
            or fact.salary_min is distinct from parsed.low
            or fact.salary_max is distinct from parsed.high
            or (fact.monthly_salary_million_vnd is null) <> (parsed.monthly is null)
            or abs(fact.monthly_salary_million_vnd - parsed.monthly) > 1e-9""",
    )


def _check_experience(connection, controls) -> Iterator[Result]:
    rows = []
    for value in _distinct(connection, "select distinct experience_level from stg_postings"):
        parsed = experience.parse_experience(value)
        rows.append((value, str(parsed.status), parsed.min, parsed.max))
    columns = [
        ("experience_level", pa.string()),
        ("status", pa.string()),
        ("low", pa.float64()),
        ("high", pa.float64()),
    ]
    _register(connection, "current_experience", columns, rows)
    yield _no_rows(
        connection,
        "experience values unlike the current parser",
        """select 1 from fact_postings as fact
        inner join stg_postings as staged using (id)
        inner join current_experience as parsed
            on staged.experience_level is not distinct from parsed.experience_level
        where fact.experience_status is distinct from parsed.status
            or fact.experience_min is distinct from parsed.low
            or fact.experience_max is distinct from parsed.high""",
    )


def _check_roles(connection, controls) -> Iterator[Result]:
    # Only candidates can be Data/AI, which the enrichment enforces; all titles take too long.
    query = "select distinct job_title from stg_postings where is_tech_candidate"
    rows = [(title, classify.classify_title(title).role) for title in _distinct(connection, query)]
    _register(connection, "current_role", [("title", pa.string()), ("role", pa.string())], rows)
    yield _no_rows(
        connection,
        "roles unlike the current rules",
        """select 1 from fact_postings as fact
        inner join stg_postings as staged using (id)
        inner join current_role as parsed on staged.job_title is not distinct from parsed.title
        where staged.is_tech_candidate and fact.role is distinct from parsed.role""",
    )


CHECKS: tuple[Check, ...] = (
    _check_tables,
    _check_checksums,
    _check_vietjobs,
    _check_raw_years,
    _check_control_numbers,
    _check_same_ids,
    _check_marts_follow_staging,
    _check_marts_follow_parquet,
    _check_definitions,
    _check_columns,
    _check_salaries,
    _check_experience,
    _check_roles,
)


def _error_text(error: Exception) -> str:
    # Other DuckDB errors may quote a value of the data; these name only files and objects.
    safe = (duckdb.CatalogException, duckdb.BinderException, duckdb.IOException, OSError)
    detail = str(error).split("\n")[0] if isinstance(error, safe) else "details withheld"
    return f"{type(error).__name__}: {detail}"


def _results(connection, check: Check, controls: Controls) -> Iterator[Result]:
    """The results of one check; a check that cannot run is one failed result."""
    try:
        yield from check(connection, controls)
    except (duckdb.Error, pa.ArrowException, OSError) as error:
        name = check.__name__.removeprefix("_check_").replace("_", " ")
        yield Result(f"{name} could not run", "a result", _error_text(error), "FAIL")


def _connect(warehouse: Path) -> duckdb.DuckDBPyConnection:
    limits = {
        "memory_limit": config.DUCKDB_MEMORY_LIMIT,
        "threads": config.DUCKDB_THREADS,
        "temp_directory": str(config.WORK_DIR / "duckdb_tmp"),
    }
    try:
        return duckdb.connect(str(warehouse), read_only=True, config=limits)
    except duckdb.Error as error:
        raise VnjobsError(
            f"cannot open {warehouse}; close other programs using it, or delete it and run "
            f"`vnjobs build`: {error}"
        ) from error


def run(controls: Controls | None = None) -> None:
    """Run every check on the warehouse. ``controls`` replaces the numbers of the real data."""
    controls = controls or real_controls()
    warehouse = config.warehouse_path()
    if not warehouse.is_file():
        raise VnjobsError(f"{warehouse} is missing, run `vnjobs build` to create it")

    failed: list[str] = []
    total = warnings = 0
    with _connect(warehouse) as connection:
        for check in CHECKS:
            for result in _results(connection, check, controls):
                print(result.line(), flush=True)
                total += 1
                warnings += result.status == "warn"
                if result.status == "FAIL":
                    failed.append(result.name)
        missing = _missing_tables(connection)

    if missing:
        raise VnjobsError(f"{warehouse} lacks the tables {', '.join(missing)}; run `vnjobs build`")
    if failed:
        raise VnjobsError(
            f"{len(failed)} of {total} checks failed ({'; '.join(failed)}); run `vnjobs build` "
            "if the warehouse is old, `vnjobs ingest` if a source file is missing"
        )
    note = f", {warnings} of them with a warning" if warnings else ""
    print(f"check: {total} checks passed{note}")
