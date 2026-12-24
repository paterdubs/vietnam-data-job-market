"""Turn the free-text fields of the deduplicated postings into typed Parquet tables.

Every distinct value is parsed once and joined back by DuckDB, so the outputs are keyed by
posting id alone and hold no posting text, company name or contact detail. The tables are
written to a new folder that replaces the previous one as a whole.
"""

import os
import re
import shutil
import tempfile
import time
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from vnjobs import VnjobsError, config
from vnjobs.normalize import experience, location, salary
from vnjobs.roles import classify
from vnjobs.skills import extract

OUTPUT_FOLDER = "enrich"

POSTING_TABLE = "posting_enrichment"
PROVINCE_TABLE = "posting_province"
SKILL_TABLE = "posting_skill"
SKILL_DIMENSION_TABLE = "skill"

# Long text is streamed in batches of this many postings to stay within the memory limit.
TEXT_BATCH_ROWS = 2_000

# --- Entry level -------------------------------------------------------------
# All patterns run on folded text: lower case, no accents, "đ" written as "d".

_COMBINING = re.compile("[\u0300-\u036f]")
_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"))
_HORIZONTAL_SPACE = re.compile(r"[^\S\n]+")

_TITLE_NEWCOMER = re.compile(r"\b(?:thuc tap|internships?|interns?|freshers?)\b")
# Staff who look after interns are not interns themselves.
_TITLE_SUPERVISOR = re.compile(
    r"\b(?:truong (?:nhom|phong|bo phan)|chuyen vien|chuyen gia|nhan vien|giang vien|leader"
    r"|giam sat) (?:phu trach )?(?:dao tao|huong dan|quan ly|kem cap|giam sat)(?: cho)?(?: cac)?"
    r" (?:thuc tap(?: sinh)?|interns?|freshers?)\b"
    r"|\binterns? (?:mentor|trainer|coordinator|supervisor)\b"
)

_EXPERIENCE = r"(?:kinh nghiem|kn\b|tay nghe)"
_NOT = r"(?:khong|ko)"
# Waiving management or industry experience says nothing about having no experience at all.
_NOT_NARROWED = r"(?! (?:quan ly|lanh dao|ve\b|nganh\b|trong (?:nganh|linh vuc)))"
_TRAINING = r"(?:dao tao|huong dan|training|chi viec|van (?:duoc|co the|nhan|ung tuyen))"

_WELCOME = tuple(
    re.compile(pattern)
    for pattern in (
        rf"\b(?:{_NOT} (?:yeu cau|can|doi hoi|bat buoc)(?: phai)?(?: co)?(?: truoc)?"
        rf"|chua (?:can|yeu cau)(?: co)?|chua co) {_EXPERIENCE}{_NOT_NARROWED}",
        rf"\b{_EXPERIENCE} ?: ?(?:{_NOT} (?:yeu cau|can)|chua co)\b",
        rf"\b{_NOT} co {_EXPERIENCE}{_NOT_NARROWED}[^.;!?\n]{{0,40}}?\b{_TRAINING}",
        r"\bchua co(?: thi)?(?: se)?(?: duoc)?(?: cong ty)? (?:dao tao|huong dan)\b",
        rf"\bchua (?:biet (?:viec|nghe|gi)|tung (?:lam|di lam))\b[^.;!?\n]{{0,40}}?\b{_TRAINING}",
        r"\bno (?:prior |previous )?experience (?:is )?(?:required|needed|necessary)\b",
        r"\bexperience (?:is )?not (?:required|necessary)\b",
    )
)
_GRADUATES = re.compile(
    r"\b(?:freshers?|fresh graduates?|sinh vien nam cuoi"
    r"|(?:moi|vua)(?: moi)? (?:ra truong|tot nghiep))\b"
)
# "Train the freshers" is a duty of the job, not an invitation to them.
_DUTY_BEFORE = re.compile(
    r"(?<!duoc )(?<!nhan )\b(?:dao tao|huong dan|kem cap|mentor|coach|quan ly)(?: cho)?(?: cac)?"
    r"(?: ban)?(?: sinh vien)? $"
)
_REFUSED_BEFORE = re.compile(
    r"(?:\b(?:khong|ko|chua)(?: co)?(?: se)?(?: duoc)? (?:nhan|tuyen|chap nhan|xet|phu hop|danh cho"
    r"|ap dung|uu tien|phai)|\btu choi)\b[^,:()+\-]{0,30}$"
)
_REFUSED_AFTER = re.compile(
    r"^[^.;!?\n,(+\-]{0,30}?\b(?:(?:khong|ko|dung) (?:ung tuyen|nop|apply|lien he|gui)"
    r"|(?:khong|ko) (?:duoc )?(?:nhan|xet|tuyen|chap nhan))\b"
)
_CLAUSE_END = re.compile(r"[.;!?\n•]| [-–+*] ")
_CONTEXT = 80


def fold(text: str | None) -> str:
    """Lower case without accents, single spaces; line breaks are kept."""
    decomposed = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
    plain = _COMBINING.sub("", decomposed).translate(_INVISIBLE)
    return _HORIZONTAL_SPACE.sub(" ", plain.replace("\r", "\n"))


def title_names_newcomer(title: str | None) -> bool:
    """The title asks for an intern or a fresher."""
    return bool(_TITLE_NEWCOMER.search(_TITLE_SUPERVISOR.sub(" ", fold(title))))


def job_type_is_internship(job_type: str | None) -> bool:
    return fold(job_type).strip() == "thuc tap"


def _refused(text: str, start: int, end: int) -> bool:
    before = _CLAUSE_END.split(text[max(0, start - _CONTEXT) : start])[-1]
    after = text[end : end + _CONTEXT]
    return bool(_REFUSED_BEFORE.search(before) or _REFUSED_AFTER.search(after))


def text_accepts_no_experience(text: str | None) -> bool:
    """Some sentence invites people without experience and no wording takes it back."""
    folded = fold(text)
    for pattern in _WELCOME:
        if any(not _refused(folded, *match.span()) for match in pattern.finditer(folded)):
            return True
    return any(
        not _refused(folded, *match.span())
        and not _DUTY_BEFORE.search(folded[max(0, match.start() - _CONTEXT) : match.start()])
        for match in _GRADUATES.finditer(folded)
    )


# --- Lookup tables, one row per distinct source value ------------------------


def _salary_row(value: str | None) -> dict:
    parsed = salary.parse_salary(value)
    return {
        "salary": value,
        "salary_status": str(parsed.status),
        "salary_min": parsed.min,
        "salary_max": parsed.max,
        "salary_currency": None if parsed.currency is None else str(parsed.currency),
        "salary_period": None if parsed.period is None else str(parsed.period),
        "is_one_sided": parsed.is_one_sided,
        "salary_unparsed_reason": None if parsed.reason is None else str(parsed.reason),
        "monthly_million_vnd": salary.monthly_million_vnd(parsed, config.USD_TO_VND),
    }


def _experience_row(value: str | None) -> dict:
    parsed = experience.parse_experience(value)
    return {
        "experience_level": value,
        "experience_status": str(parsed.status),
        "experience_min": parsed.min,
        "experience_max": parsed.max,
    }


def _title_row(value: str | None) -> dict:
    result = classify.classify_title(value)
    return {
        "job_title": value,
        "role": result.role,
        "role_rule": result.rule,
        "matched_roles": list(result.matched_roles),
        "entry_from_title": title_names_newcomer(value),
    }


def _job_type_row(value: str | None) -> dict:
    return {"job_type": value, "entry_from_job_type": job_type_is_internship(value)}


def _province_rows(value: str | None) -> Iterator[dict]:
    for share in location.parse_location(value):
        yield {
            "location": value,
            "province": share.province,
            "weight": share.weight,
            "old_provinces": list(share.old_provinces),
        }


_SALARY_SCHEMA = pa.schema(
    [
        ("salary", pa.string()),
        ("salary_status", pa.string()),
        ("salary_min", pa.int64()),
        ("salary_max", pa.int64()),
        ("salary_currency", pa.string()),
        ("salary_period", pa.string()),
        ("is_one_sided", pa.bool_()),
        ("salary_unparsed_reason", pa.string()),
        ("monthly_million_vnd", pa.float64()),
    ]
)
_EXPERIENCE_SCHEMA = pa.schema(
    [
        ("experience_level", pa.string()),
        ("experience_status", pa.string()),
        ("experience_min", pa.float64()),
        ("experience_max", pa.float64()),
    ]
)
_TITLE_SCHEMA = pa.schema(
    [
        ("job_title", pa.string()),
        ("role", pa.string()),
        ("role_rule", pa.string()),
        ("matched_roles", pa.list_(pa.string())),
        ("entry_from_title", pa.bool_()),
    ]
)
_JOB_TYPE_SCHEMA = pa.schema([("job_type", pa.string()), ("entry_from_job_type", pa.bool_())])
_PROVINCE_SCHEMA = pa.schema(
    [
        ("location", pa.string()),
        ("province", pa.string()),
        ("weight", pa.float64()),
        ("old_provinces", pa.list_(pa.string())),
    ]
)
_TEXT_FLAG_SCHEMA = pa.schema([("id", pa.int64()), ("entry_from_text", pa.bool_())])
_SKILL_SCHEMA = pa.schema(
    [
        ("id", pa.int64()),
        ("skill", pa.string()),
        ("in_description", pa.bool_()),
        ("in_requirements", pa.bool_()),
    ]
)

# --- Queries -----------------------------------------------------------------

_POSTINGS_QUERY = """
with joined as (
    select
        postings.id,
        salaries.* exclude (salary),
        experiences.* exclude (experience_level),
        titles.role,
        titles.role_rule,
        titles.matched_roles,
        postings.is_it_industry or titles.role <> $other as is_tech,
        coalesce(
            experiences.experience_min = 0 or experiences.experience_max < 1, false
        ) as entry_from_experience,
        titles.entry_from_title,
        job_types.entry_from_job_type,
        text_flags.entry_from_text
    from warehouse.stg_postings as postings
    inner join salary_values as salaries
        on postings.salary is not distinct from salaries.salary
    inner join experience_values as experiences
        on postings.experience_level is not distinct from experiences.experience_level
    inner join title_values as titles
        on postings.job_title is not distinct from titles.job_title
    inner join job_type_values as job_types
        on postings.job_type is not distinct from job_types.job_type
    left join text_flags on postings.id = text_flags.id
)

select
    *,
    entry_from_experience
    or entry_from_title
    or entry_from_job_type
    or coalesce(entry_from_text, false) as is_entry_level
from joined
order by id
"""

_PROVINCES_QUERY = """
select
    postings.id,
    provinces.province,
    provinces.weight,
    provinces.old_provinces
from warehouse.stg_postings as postings
inner join province_values as provinces
    on postings.location is not distinct from provinces.location
order by postings.id, provinces.province
"""

# The convention counts the text only when the field asks for exactly one year.
_ONE_YEAR_QUERY = """
select postings.id
from warehouse.stg_postings as postings
inner join experience_values as experiences
    on postings.experience_level is not distinct from experiences.experience_level
where experiences.experience_min = 1 and experiences.experience_max = 1
"""


def output_dir() -> Path:
    """The folder the Parquet tables are published in."""
    return config.interim_dir() / OUTPUT_FOLDER


def _connect(warehouse: Path) -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect(
        config={
            "memory_limit": config.DUCKDB_MEMORY_LIMIT,
            "threads": config.DUCKDB_THREADS,
            "temp_directory": str(config.WORK_DIR / "duckdb_tmp"),
        }
    )
    quoted = str(warehouse).replace("'", "''")
    connection.execute(f"attach '{quoted}' as warehouse (read_only)")
    return connection


def _distinct(connection: duckdb.DuckDBPyConnection, column: str) -> list[str | None]:
    query = f"select distinct {column} from warehouse.stg_postings"
    return [row[0] for row in connection.execute(query).fetchall()]


def _register(
    connection: duckdb.DuckDBPyConnection, name: str, rows: Iterable[dict], schema: pa.Schema
) -> int:
    table = pa.Table.from_pylist(list(rows), schema=schema)
    connection.register(name, table)
    return table.num_rows


def _timed(name: str, work: Callable[[], int]) -> None:
    started = time.perf_counter()
    _report(name, work(), started)


def _report(name: str, rows: int, started: float) -> None:
    print(f"enrich: {name}: {rows} rows in {time.perf_counter() - started:.1f} s", flush=True)


def _text_batches(
    connection: duckdb.DuckDBPyConnection, query: str, parameters: list | None = None
) -> Iterator[tuple[int, str | None, str | None]]:
    """Stream (id, description, requirements) without holding all the text at once."""
    reader = connection.sql(query, params=parameters).to_arrow_reader(TEXT_BATCH_ROWS)
    for batch in reader:
        yield from zip(*(batch.column(i).to_pylist() for i in range(3)), strict=True)


def _read_text_flags(connection: duckdb.DuckDBPyConnection, raw_file: Path) -> int:
    ids = connection.sql(_ONE_YEAR_QUERY).to_arrow_table()
    connection.register("one_year", ids)
    # Staging keeps long text for technology candidates only, so this reads the source file.
    query = """
        select id, job_description, requirements
        from read_parquet($1)
        semi join one_year using (id)
    """
    rows = [
        {
            "id": posting_id,
            "entry_from_text": text_accepts_no_experience(description)
            or text_accepts_no_experience(requirements),
        }
        for posting_id, description, requirements in _text_batches(
            connection, query, [str(raw_file)]
        )
    ]
    if len(rows) != ids.num_rows:
        raise VnjobsError(
            f"{raw_file.name} holds {len(rows)} of the {ids.num_rows} postings read from the "
            "warehouse; the two come from different data, run `vnjobs build` again"
        )
    return _register(connection, "text_flags", rows, _TEXT_FLAG_SCHEMA)


def _skills_of(posting_id: int, description: str | None, requirements: str | None) -> list[dict]:
    in_description = {match.name for match in extract.extract_skills(description or "")}
    in_requirements = {match.name for match in extract.extract_skills(requirements or "")}
    return [
        {
            "id": posting_id,
            "skill": name,
            "in_description": name in in_description,
            "in_requirements": name in in_requirements,
        }
        for name in sorted(in_description | in_requirements)
    ]


def _skill_table(connection: duckdb.DuckDBPyConnection) -> pa.Table:
    query = """
        select text.id, text.job_description, text.requirements
        from warehouse.stg_tech_text as text
        semi join tech_ids using (id)
    """
    rows = [row for posting in _text_batches(connection, query) for row in _skills_of(*posting)]
    table = pa.Table.from_pylist(rows, schema=_SKILL_SCHEMA)
    return table.sort_by([("id", "ascending"), ("skill", "ascending")])


def _skill_dimension() -> pa.Table:
    skills = extract.load_taxonomy().values()
    return pa.table(
        {
            "skill": pa.array([s.name for s in skills], pa.string()),
            "skill_group": pa.array([s.group for s in skills], pa.string()),
            "is_generic": pa.array([s.generic for s in skills], pa.bool_()),
        }
    )


def _check(connection: duckdb.DuckDBPyConnection, postings: pa.Table) -> None:
    """Fail loudly instead of publishing tables that would silently lose postings."""
    connection.register("enriched", postings)
    expected = connection.execute("select count(*) from warehouse.stg_postings").fetchall()[0][0]
    if postings.num_rows != expected:
        raise VnjobsError(f"{POSTING_TABLE} has {postings.num_rows} rows for {expected} postings")
    missed = connection.execute(
        """
        select count(*)
        from enriched
        inner join warehouse.stg_postings as staged using (id)
        where enriched.role <> ? and not staged.is_tech_candidate
        """,
        [classify.OTHER],
    ).fetchall()[0][0]
    if missed:
        raise VnjobsError(
            f"{missed} Data/AI postings are not technology candidates, so their text was not "
            "kept; widen the title filter of stg_postings"
        )


def _build_tables(connection: duckdb.DuckDBPyConnection, raw_file: Path, folder: Path) -> None:
    """Parse, join and write every table into ``folder``."""
    lookups = (
        ("salary_values", "salary", _salary_row, _SALARY_SCHEMA),
        ("experience_values", "experience_level", _experience_row, _EXPERIENCE_SCHEMA),
        ("title_values", "job_title", _title_row, _TITLE_SCHEMA),
        ("job_type_values", "job_type", _job_type_row, _JOB_TYPE_SCHEMA),
    )
    for name, column, parse, schema in lookups:
        started = time.perf_counter()
        values = _distinct(connection, column)
        rows = _register(connection, name, map(parse, values), schema)
        _report(f"distinct {column}", rows, started)
    _timed(
        "distinct location x province",
        lambda: _register(
            connection,
            "province_values",
            (row for value in _distinct(connection, "location") for row in _province_rows(value)),
            _PROVINCE_SCHEMA,
        ),
    )
    _timed("text of one-year postings", lambda: _read_text_flags(connection, raw_file))

    def write(name: str, table: pa.Table) -> int:
        pq.write_table(table, folder / f"{name}.parquet", compression="zstd")
        return table.num_rows

    def write_postings() -> int:
        postings = connection.sql(
            _POSTINGS_QUERY, params={"other": classify.OTHER}
        ).to_arrow_table()
        _check(connection, postings)
        tech = connection.sql("select id from enriched where is_tech").to_arrow_table()
        connection.register("tech_ids", tech)
        return write(POSTING_TABLE, postings)

    _timed(POSTING_TABLE, write_postings)
    _timed(
        PROVINCE_TABLE,
        lambda: write(PROVINCE_TABLE, connection.sql(_PROVINCES_QUERY).to_arrow_table()),
    )
    _timed(SKILL_TABLE, lambda: write(SKILL_TABLE, _skill_table(connection)))
    _timed(SKILL_DIMENSION_TABLE, lambda: write(SKILL_DIMENSION_TABLE, _skill_dimension()))


def _replace_folder(new: Path, target: Path) -> None:
    """Swap ``new`` into ``target``; on failure the previous folder stays in place."""
    retired = new.with_name(new.name + ".old")
    if target.exists():
        os.replace(target, retired)
    try:
        os.replace(new, target)
    except OSError:
        if retired.exists():
            os.replace(retired, target)
        raise
    shutil.rmtree(retired, ignore_errors=True)


def run() -> None:
    """Write the enrichment tables for the postings now in the warehouse."""
    warehouse = config.warehouse_path()
    raw_file = config.raw_dir() / config.POSTINGS_FILE.filename
    if not raw_file.is_file():
        raise VnjobsError(f"{raw_file} is missing, run `vnjobs ingest` first")
    if not warehouse.is_file():
        raise VnjobsError(f"{warehouse} is missing, run `vnjobs build` to create it")
    target = output_dir()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        config.WORK_DIR.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(dir=target.parent, prefix=f".{OUTPUT_FOLDER}-"))
        try:
            with _connect(warehouse) as connection:
                _build_tables(connection, raw_file, folder)
            _replace_folder(folder, target)
        finally:  # also runs on Ctrl+C; a published folder is no longer at this path
            shutil.rmtree(folder, ignore_errors=True)
    except (duckdb.Error, pa.ArrowException, OSError) as error:
        raise VnjobsError(f"enrichment failed: {error}") from error
