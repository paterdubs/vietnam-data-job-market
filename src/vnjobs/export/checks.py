"""The checks a published folder passes before it replaces the old one, and in the tests.

Listed files, listed columns and known values only, so that posting text, company names and
contact details cannot slip into a public repository.
"""

import json
import re
import zlib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import yaml

from vnjobs import VnjobsError, config, roadmap
from vnjobs.export import tables
from vnjobs.roles import classify
from vnjobs.salary_model import predict, settings
from vnjobs.skills import extract

SIZE_LIMIT_BYTES = 25 * 1000 * 1000
MAX_TEXT_LENGTH = 80

FORBIDDEN_COLUMNS = frozenset(
    "id company_key company_name company job_title title job_description description "
    "requirements benefits location content_md5 title_group".split()
)

_ERROR_CATEGORIES = """
misspelled_name wording_not_in_taxonomy context_rule_too_strict company_introduction team_name
part_of_opposite_term profile_link_counted_as_tool label_conflicts_with_guide extractor_rule
known_reader_difference wording_not_recognised district_abbreviation district_without_prefix
several_addresses_in_one_string
"""


def read_csv(path: Path) -> pd.DataFrame:
    """Every cell as the text of the file, so that copies keep the published digits."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


@dataclass(frozen=True)
class Vocabulary:
    """The only texts a published table may hold, by kind."""

    patterns: Mapping[str, re.Pattern]

    def allows(self, kind: str, value: str) -> bool:
        return self.patterns[kind].fullmatch(value) is not None


def _pattern(values=(), regex: str = "") -> re.Pattern:
    alternatives = [re.escape(value) for value in sorted(values)]
    if regex:
        alternatives.append(regex)
    return re.compile("|".join(alternatives))


def _accepted_values(column: str) -> set[str]:
    """The values the dbt project accepts in a column of ``fact_postings``."""
    path = config.DBT_DIR / "models" / "marts" / "marts.yml"
    models = yaml.safe_load(path.read_text(encoding="utf-8"))["models"]
    columns = next(m for m in models if m["name"] == "fact_postings")["columns"]
    tests = next(c for c in columns if c["name"] == column)["data_tests"]
    for test in tests:
        if isinstance(test, dict) and "accepted_values" in test:
            return set(test["accepted_values"]["arguments"]["values"])
    raise VnjobsError(f"marts.yml lists no accepted values for {column}")


@cache
def vocabulary() -> Vocabulary:
    """Built from the files of the project, never from the data being checked."""
    skills = extract.load_taxonomy().values()
    seed = config.DBT_DIR / "seeds" / "province_map.csv"
    provinces = set(pd.read_csv(seed, encoding="utf-8")["new_province"]) | {"unknown"}
    names = {skill.name for skill in skills}
    roles = {*roadmap.ROLES, classify.OTHER, "Tất cả Data/AI"}
    bands = _accepted_values("experience_band")
    sources = {"A", "B", "C", "AB", "all"}
    years = r"20\d\d"
    sets: dict[str, set[str]] = {
        "skill": names,
        "skill_group": {skill.group for skill in skills},
        "role": roles,
        "province": provinces | {"TP. Hồ Chí Minh + Hà Nội"},
        "experience_band": bands,
        "source": sources,
        "posting_scope": {"all", "data_ai"},
        "entry_counting": {"text", "all_signals"},
        "source_row": sources | {"all, every year"},
        "role_or_source": roles | sources,
        "structure_item": roles
        | provinces
        | bands
        | _accepted_values("industry_group")
        | _accepted_values("job_level")
        | {"Các mục dưới 30 tin"},
        "ordering_item": roles | provinces | bands | names,
        "error_value": roles | bands | sources | {"Data/AI", "other technology"},
        "salary_measure": set(tables.MAIN_MEASURES),
        "entry_measure": {"experience_field", "field_title_job_type", "full"},
        "count_scenario": {"all", "one_per_company_title", "drop_top_1pct", "with_reposts"},
        "source_scenario": {"all", "drop_A", "drop_B", "drop_C", "only_A"},
        "denominator": {"all_postings", "known_place"},
        "dimension": {"role", "job_level", "industry_group", "experience_band", "province"},
        "breakdown": {
            "all",
            "entry_level",
            "role",
            "experience",
            "source_group",
            "role_experience",
            "role_entry_level",
            "role_source_group",
        },
        "interval_kind": {"company", "wilson"},
        "profile": {"none", "excel", "excel_sql", "python_sql", "sql_powerbi_excel"},
        "model_name": {"form", "role_experience_median"},
        "error_dimension": {"role", "experience_band", "source_group", "year", "data_ai"},
        "basis": {"raw", "deduplicated"},
        "grouping": {"abc", "ab_merged"},
        "method": {"symmetric", "start_year", "end_year"},
        "component": {"total", "composition", "within", "interaction"},
        "part": {"trend", "current"},
        "result_name": {
            "salary_nominal",
            "salary_real",
            "entry_field",
            "entry_text",
            "disclosure",
            "salary_by_experience",
            "top_provinces",
            "top_skills",
            "role_order",
            "role_salary_order",
        },
        "verdict": {"tăng", "giảm", "chưa đủ bằng chứng", "không đủ tin", "gần như không đổi"},
        "pair_verdict": {
            "đi cùng cả khi tính đến vị trí",
            "chưa đủ bằng chứng đi cùng",
            "có thể chỉ do cùng nghề",
            "ít đi cùng hơn so với ngẫu nhiên",
        },
        "task": {"skills", "roles", "salary", "provinces"},
        "error_kind": {"fn", "fp", "wrong"},
        "error_category": set(_ERROR_CATEGORIES.split()),
    }
    patterns = {kind: _pattern(values) for kind, values in sets.items()}
    patterns["period"] = _pattern(regex=rf"{years}(-{years})?")
    patterns["error_value"] = _pattern(sets["error_value"], years)
    patterns["ordering_verdict"] = _pattern(
        {"giữ nguyên", "khác thành phần", "cùng nhóm, khác thứ tự", "không tăng đều"},
        r"giữ nguyên ở \d/\d vị trí đủ tin|không giảm khi kinh nghiệm tăng( \(\d/\d mức đủ tin\))?",
    )
    patterns["json"] = _pattern(
        {"test", "form", "role_experience_median", "precision", "recall", "accuracy"}
        | sets["task"],
        rf"{years}-\d\d-\d\d|\d+\.\d+(\.\d+)?",
    )
    return Vocabulary(patterns)


# --- Privacy checks -----------------------------------------------------------

_PATTERNS = {
    # First, since the digits inside a hash can also look like a phone number.
    "hash of 32 characters": re.compile(r"[0-9a-fA-F]{32}"),
    "phone number": re.compile(r"(?<![\d.,])(?:\+?84|0)(?:[ .\-]?\d){8,10}(?!\d)"),
    "email address": re.compile(r"[^\s@]+@[^\s@]+\.[A-Za-z]{2,}"),
    "URL": re.compile(r"(?i)https?://|www\."),
}
# Numbers of a table: at most seven digits before the point and no leading zero.
_NUMBER = re.compile(r"-?(0|[1-9]\d{0,6})(\.\d+)?([eE][+-]?\d+)?|True|False|")


def _blocked(file: str, column: str, problem: str) -> VnjobsError:
    # The offending value is not repeated: it may be exactly what must not be shown.
    return VnjobsError(f"export stopped, {file} column {column!r}: {problem}")


def _scan_text(file: str, column: str, value: str) -> None:
    for name, pattern in _PATTERNS.items():
        if pattern.search(value):
            raise _blocked(file, column, f"a value looks like a {name}")
    if len(value) > MAX_TEXT_LENGTH:
        raise _blocked(file, column, f"a text longer than {MAX_TEXT_LENGTH} characters")


def _check_text(file: str, column: str, kind: str, value: str, known: Vocabulary) -> None:
    _scan_text(file, column, value)
    if not known.allows(kind, value):
        raise _blocked(file, column, f"a value that is not a known {kind}")


def _check_column_names(file: str, found: list[str], allowed: list[str]) -> None:
    private = sorted(FORBIDDEN_COLUMNS.intersection(found))
    if private:
        raise VnjobsError(f"export stopped, {file} has private columns: {', '.join(private)}")
    if found != allowed:
        unexpected = sorted(set(found) ^ set(allowed))
        raise VnjobsError(f"export stopped, {file} has other columns than allowed: {unexpected}")


def _check_csv(path: Path, kinds: Mapping[str, str | None], known: Vocabulary) -> None:
    table = read_csv(path)
    _check_column_names(path.name, list(table.columns), list(kinds))
    for column, kind in kinds.items():
        for value in table[column].unique():
            if kind is None:
                if not _NUMBER.fullmatch(value):
                    raise _blocked(path.name, column, "a value that is not a plain number")
            elif value:
                _check_text(path.name, column, kind, value, known)


def _check_postings(path: Path, known: Vocabulary) -> None:
    table = pq.read_table(path)
    _check_column_names(path.name, table.column_names, tables.POSTINGS_SCHEMA.names)
    if (
        not table.schema.equals(tables.POSTINGS_SCHEMA, check_metadata=False)
        or table.schema.metadata
    ):
        raise VnjobsError(f"export stopped, {path.name} has other column types than allowed")
    if table["posting_no"].to_pylist() != list(range(1, table.num_rows + 1)):
        raise _blocked(path.name, "posting_no", "not the numbers 1 to the number of rows")
    for role in set(table["role"].to_pylist()):
        _check_text(path.name, "role", "role", str(role), known)
    for skill in {name for names in table["skills"].to_pylist() for name in names}:
        _check_text(path.name, "skills", "skill", str(skill), known)


def _leaves(value: object, name: str = "") -> Iterator[tuple[str, object]]:
    """Every key and every scalar of a JSON value, with the key it sits under."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield "key", key
            yield from _leaves(item, key)
    elif isinstance(value, list):
        for item in value:
            yield from _leaves(item, name)
    else:
        yield name, value


def _check_json(path: Path, keys: tuple[str, ...], known: Vocabulary) -> None:
    content = json.loads(path.read_text(encoding="utf-8"))
    _check_column_names(path.name, list(content), list(keys))
    for name, value in _leaves(content):
        if name == "key":
            _scan_text(path.name, "key", value)
            if value in FORBIDDEN_COLUMNS:
                raise VnjobsError(f"export stopped, {path.name} has the private key {value!r}")
        elif isinstance(value, str):
            _check_text(path.name, name, "json", value, known)


def _check_model(folder: Path, known: Vocabulary) -> None:
    """The model may hold the form inputs and counts, and no words taken from postings."""
    model = predict.load_model(folder)
    fitted = model.fitted
    if fitted.spec.detailed or fitted.space.words is not None or fitted.space.svd is not None:
        raise VnjobsError("export stopped, the salary model is not the web form version")
    kinds = {"skill": "skill", "role": "role", "experience": "experience_band"}
    kinds["province"] = "province"
    values = [("role", name) for name in model.roles]
    values += [("province", name) for name in model.provinces]
    values += [("skill", name) for name in model.skills]
    for role, band, names in model.similar:
        values += [("role", role), ("experience_band", band)]
        values += [("province", name) for name in names]
    for feature in fitted.space.table.feature_names_:
        if feature in ("skill_count", "is_tech", "years_from_2024"):
            continue
        prefix, _, name = feature.partition("=")
        if prefix not in kinds:
            raise _blocked(settings.MODEL_FILE, "features", "a feature of an unexpected kind")
        values.append((kinds[prefix], name))
    for kind, value in values:
        _check_text(settings.MODEL_FILE, kind, kind, value, known)
    content = zlib.decompress((folder / settings.MODEL_FILE).read_bytes()).decode("latin-1")
    for name in ("email address", "hash of 32 characters"):
        if _PATTERNS[name].search(content):
            raise _blocked(settings.MODEL_FILE, "content", f"bytes that look like a {name}")


def check_published(folder: Path) -> None:
    """Raise unless ``folder`` holds exactly the published files and nothing private."""
    found = {path.name for path in folder.iterdir()}
    expected = set(tables.published_files())
    if found != expected:
        raise VnjobsError(
            f"export stopped, files differ from the published list: {sorted(found ^ expected)}"
        )
    size = sum(path.stat().st_size for path in folder.iterdir())
    if size >= SIZE_LIMIT_BYTES:
        raise VnjobsError(f"export stopped, {size} bytes is over the limit of {SIZE_LIMIT_BYTES}")
    known = vocabulary()
    for table in tables.TABLES:
        _check_csv(folder / table.name, table.kinds, known)
    _check_csv(folder / tables.CATALOG_FILE, tables.CATALOG_KINDS, known)
    _check_postings(folder / tables.POSTINGS_FILE, known)
    for document in tables.DOCUMENTS:
        _check_json(folder / document.name, document.keys, known)
    _check_model(folder, known)
    # These are written by this module and name the sources, so links are expected in them.
    for name in (tables.MANIFEST_FILE, tables.README_FILE, tables.LICENSE_FILE):
        content = (folder / name).read_text(encoding="utf-8")
        for problem in ("phone number", "email address", "hash of 32 characters"):
            if _PATTERNS[problem].search(content):
                raise _blocked(name, "text", f"a value looks like a {problem}")
