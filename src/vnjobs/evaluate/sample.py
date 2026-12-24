"""Draw the labelled samples and give every consumer the same way to read them.

Run ``python -m vnjobs.evaluate.sample`` after the staging models are built. It writes one
``plan.json`` per split: the sampled ids, their strata and the size of every stratum, so that
results can later be weighted back to the population. Posting text never enters these files.

The patterns below only decide which postings are likely to be drawn. They never decide a
label.
"""

import hashlib
import json
import math
import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb

from vnjobs import config

SEED = 20261224
LABELS_DIR = config.DATA_DIR / "labels"
SPLITS = ("dev", "test")
TASKS = ("skills", "roles", "salary", "provinces")
LABELER = "llm_draft"
MIN_STRATUM = 10

SIZES: Mapping[str, int] = {"skills": 100, "roles": 150, "salary": 100, "provinces": 100}

# Per split. The domains are deliberately not proportional to the population.
QUOTAS: Mapping[str, Mapping[str, int]] = {
    "skills": {"data_title": 55, "it_industry": 45},
    "roles": {
        "analyst": 18,
        "bi": 14,
        "engineer": 14,
        "scientist": 8,
        "ai_ml": 18,
        "dba": 10,
        "near": 40,
        "it": 14,
        "other": 14,
    },
    "salary": {
        "vnd_numeric": 8,
        "vnd_month": 6,
        "million_range": 22,
        "million_single": 20,
        "usd": 10,
        "not_monthly": 14,
        "no_number": 8,
        "other": 12,
    },
    "provinces": {"one": 28, "merged": 22, "several": 20, "no_province": 20, "no_accent": 10},
}

ROLES = (
    "Data Analyst",
    "BI",
    "Data Engineer",
    "Data Scientist",
    "AI/ML Engineer",
    "Database Administrator",
    "Khác",
)

SKILL_GROUPS: Mapping[str, tuple[str, ...]] = {
    "language": (
        "Python", "SQL", "R", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go",
        "Scala", "PHP", "Ruby", "Rust", "Kotlin", "Swift", "Dart", "VBA", "Shell",
        "PowerShell", "MATLAB", "SAS", "HTML", "CSS", "DAX", "Objective-C", "Solidity",
    ),
    "bi": (
        "Power BI", "Tableau", "Looker", "Looker Studio", "Qlik", "Metabase", "Superset",
        "SSRS", "SSAS", "Power Query", "Google Analytics", "SPSS",
    ),
    "spreadsheet": ("Excel", "Google Sheets"),
    "database": (
        "SQL Server", "MySQL", "PostgreSQL", "Oracle", "MongoDB", "Redis", "Elasticsearch",
        "Cassandra", "SQLite", "MariaDB", "DynamoDB", "NoSQL", "Neo4j", "Vector Database",
        "HBase", "IBM DB2", "Firebase",
    ),
    "cloud": ("AWS", "Azure", "GCP", "BigQuery", "Redshift", "Snowflake", "Databricks"),
    "pipeline": (
        "ETL", "Airflow", "dbt", "SSIS", "Informatica", "Talend", "NiFi", "Kafka", "CDC",
        "Data Warehouse", "Data Lake", "Data Modeling",
    ),
    "big_data": ("Spark", "Hadoop", "Hive", "Flink", "Trino", "Iceberg", "Delta Lake"),
    "ml": (
        "Machine Learning", "Deep Learning", "AI", "NLP", "Computer Vision", "Statistics",
        "TensorFlow", "PyTorch", "Keras", "scikit-learn", "Pandas", "NumPy", "OpenCV",
        "XGBoost", "LightGBM", "YOLO", "MLOps", "MLflow", "OCR", "Recommender Systems",
        "Time Series",
    ),
    "llm": (
        "LLM", "Generative AI", "RAG", "Prompt Engineering", "LangChain", "LangGraph",
        "Fine-tuning", "AI Agents", "Hugging Face", "OpenAI API",
    ),
    "dev_tools": (
        "Git", "Docker", "Kubernetes", "Linux", "CI/CD", "Jenkins", "Terraform", "Ansible",
        "REST API", "Microservices", "Node.js", "React", "Angular", "Vue.js", ".NET",
        "Spring", "Django", "FastAPI", "Flask", "Laravel", "Jira", "Figma", "Postman",
        "Selenium", "RabbitMQ", "Nginx", "Grafana", "Prometheus", "gRPC", "Flutter", "Next.js",
        "jQuery", "Bootstrap", "Unity",
    ),
}  # fmt: skip
SKILLS = tuple(name for names in SKILL_GROUPS.values() for name in names)

# Resolution 202/2025/QH15: province today -> provinces before the merger.
PROVINCE_MERGERS: Mapping[str, tuple[str, ...]] = {
    "Tuyên Quang": ("Hà Giang", "Tuyên Quang"),
    "Lào Cai": ("Yên Bái", "Lào Cai"),
    "Thái Nguyên": ("Bắc Kạn", "Thái Nguyên"),
    "Phú Thọ": ("Vĩnh Phúc", "Hòa Bình", "Phú Thọ"),
    "Bắc Ninh": ("Bắc Giang", "Bắc Ninh"),
    "Hưng Yên": ("Thái Bình", "Hưng Yên"),
    "Hải Phòng": ("Hải Dương", "Hải Phòng"),
    "Ninh Bình": ("Hà Nam", "Nam Định", "Ninh Bình"),
    "Quảng Trị": ("Quảng Bình", "Quảng Trị"),
    "Đà Nẵng": ("Quảng Nam", "Đà Nẵng"),
    "Quảng Ngãi": ("Kon Tum", "Quảng Ngãi"),
    "Gia Lai": ("Bình Định", "Gia Lai"),
    "Khánh Hòa": ("Ninh Thuận", "Khánh Hòa"),
    "Lâm Đồng": ("Đắk Nông", "Bình Thuận", "Lâm Đồng"),
    "Đắk Lắk": ("Phú Yên", "Đắk Lắk"),
    "TP. Hồ Chí Minh": ("Bà Rịa–Vũng Tàu", "Bình Dương", "TP. Hồ Chí Minh"),
    "Đồng Nai": ("Bình Phước", "Đồng Nai"),
    "Tây Ninh": ("Long An", "Tây Ninh"),
    "Cần Thơ": ("Sóc Trăng", "Hậu Giang", "Cần Thơ"),
    "Vĩnh Long": ("Bến Tre", "Trà Vinh", "Vĩnh Long"),
    "Đồng Tháp": ("Tiền Giang", "Đồng Tháp"),
    "Cà Mau": ("Bạc Liêu", "Cà Mau"),
    "An Giang": ("Kiên Giang", "An Giang"),
    **{
        name: (name,)
        for name in (
            "Hà Nội", "Huế", "Quảng Ninh", "Cao Bằng", "Điện Biên", "Lai Châu", "Lạng Sơn",
            "Sơn La", "Thanh Hóa", "Nghệ An", "Hà Tĩnh",
        )
    },
}  # fmt: skip
UNKNOWN_PROVINCE = "unknown"

SALARY_FIELDS = ("min", "max", "currency", "period", "is_one_sided", "status")
CURRENCIES = ("VND", "USD", None)
PERIODS = ("month", "week", "day", "hour", None)
SALARY_STATUSES = ("ok", "not_disclosed", "negotiable", "implausible", "unparsed")

# A phone number starts with +84, 84 or 0 and then 2-9. It is not preceded by a digit or a digit
# group separator, and no spaced dash may follow the leading 0, so that amounts and ranges such
# as "10.000.000" or "0 - 30.000.000" survive.
_PHONE = re.compile(
    r"(?<!\d)(?<!\d[.,])(?:"
    r"(?:\+84|\(\+?84\)|\(?0\)?)[ .\-()]{0,2}[235789](?:[ .\-()]{0,3}\d){7,9}"
    r"|84[35789]\d{8}"
    # Hotlines; a round number such as 18000000 is an amount, not a hotline.
    r"|1[89]00(?!\d*000(?!\d))(?:[ .\-]?\d){4,6}"
    r")(?!\d)"
)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def mask_phones(text: str) -> str:
    """Replace phone numbers (and e-mail addresses) before text is shown to anyone."""
    return _EMAIL.sub("[email]", _PHONE.sub("[phone]", text))


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return plain.replace("đ", "d").replace("Đ", "D")


def normalize_value(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).lower().split())


def normalize_title(title: str) -> str:
    """Titles differing only in case, accents or punctuation count as the same title."""
    return " ".join(re.findall(r"[a-z0-9+#]+", strip_accents(title).lower()))


_TITLE_FAMILIES: tuple[tuple[str, str], ...] = (
    ("dba", r"\bdba\b|database admin|quan tri (co so du lieu|csdl|database)"),
    (
        "engineer",
        r"data (engineer|platform|architect)|ky su (du lieu|data)\b|\betl\b|data warehouse|\bdwh\b",
    ),
    ("scientist", r"data scien|khoa hoc du lieu"),
    (
        "ai_ml",
        r"\bai (engineer|developer|research)|(ky su|lap trinh( vien)?) ai\b|machine learning|"
        r"deep learning|computer vision|\bnlp\b|\bllm\b|gen ?ai\b|tri tue nhan tao|\bmlops\b",
    ),
    (
        "bi",
        r"business intelligence|power ?bi|tableau|\bbi (analyst|developer|engineer|executive)|"
        r"(chuyen vien|nhan vien|truong phong|analyst) bi\b",
    ),
    (
        "analyst",
        r"data analy|phan tich (du lieu|data)|(chuyen vien|nhan vien) du lieu|data specialist",
    ),
)


def title_family(title: str) -> str | None:
    """A rough Data/AI family of a title, used only to choose what to sample."""
    plain = strip_accents(title).lower()
    for family, pattern in _TITLE_FAMILIES:
        if re.search(pattern, plain):
            return family
    return None


def salary_form(value: str) -> str:
    text = value.strip().lower()
    if not re.search(r"\d", text):
        return "no_number"
    if re.search(r"usd|\$", text):
        return "usd"
    if re.search(r"giờ|ngày|tuần", text):
        return "not_monthly"
    if re.fullmatch(r"\d{1,3}(\.\d{3})+ - \d{1,3}(\.\d{3})+ vnd", text):
        return "vnd_numeric"
    if "vnd month" in text:
        return "vnd_month"
    if re.search(r"tri[ệê]u|\d ?tr\b", text):
        return "million_range" if re.search(r"\d[^\d]*-[^\d]*\d", text) else "million_single"
    return "other"


def salary_shape(value: str) -> str:
    return re.sub(r"\d+(?:[.,]\d+)*", "N", normalize_value(value))


def _province_pattern() -> tuple[re.Pattern[str], dict[str, tuple[str, str]]]:
    spellings: dict[str, tuple[str, str]] = {}
    for new, old_names in PROVINCE_MERGERS.items():
        for old in old_names:
            spellings[normalize_title(old)] = (new, old)
    aliases = {
        "ho chi minh": ("TP. Hồ Chí Minh", "TP. Hồ Chí Minh"),
        "hcm": ("TP. Hồ Chí Minh", "TP. Hồ Chí Minh"),
        "tphcm": ("TP. Hồ Chí Minh", "TP. Hồ Chí Minh"),
        "hn": ("Hà Nội", "Hà Nội"),
        "vung tau": ("TP. Hồ Chí Minh", "Bà Rịa–Vũng Tàu"),
    }
    spellings.update(aliases)
    alternatives = "|".join(sorted(map(re.escape, spellings), key=len, reverse=True))
    return re.compile(rf"\b(?:{alternatives})\b"), spellings


_PROVINCE_PATTERN, _PROVINCE_SPELLINGS = _province_pattern()


def address_form(value: str) -> str:
    found = [_PROVINCE_SPELLINGS[m] for m in _PROVINCE_PATTERN.findall(normalize_title(value))]
    if value.isascii():
        return "no_accent"
    if not found:
        return "no_province"
    if len({new for new, _ in found}) > 1:
        return "several"
    return "merged" if any(new != old for new, old in found) else "one"


@dataclass(frozen=True)
class Candidate:
    """One sampling unit. ``keys`` must not appear on both sides of the dev/test split."""

    id: int
    domain: str
    cell: str
    keys: tuple[str, ...]


def rank(task: str, identifier: int, seed: int = SEED) -> str:
    """A pseudo-random order that does not depend on the order rows arrive in."""
    return hashlib.sha256(f"{seed}:{task}:{identifier}".encode()).hexdigest()


def pool_small_cells(sizes: Mapping[str, int], quota: int) -> dict[str, str]:
    """Map each cell to its stratum, pooling cells too small to earn one sample."""
    pooled: list[str] = []
    kept = dict(sorted(sizes.items(), key=lambda item: (-item[1], item[0])))
    while kept:
        rest = sum(sizes[name] for name in pooled)
        total = sum(map(math.sqrt, kept.values())) + math.sqrt(rest)
        smallest = list(kept)[-1]
        # A tiny stratum can run out once keys held by the other split are skipped.
        big_enough = kept[smallest] >= MIN_STRATUM and (not pooled or rest >= MIN_STRATUM)
        if quota * math.sqrt(kept[smallest]) / total >= 1 and big_enough:
            break
        pooled.append(smallest)
        del kept[smallest]
    return {name: (name if name in kept else "rest") for name in sizes}


def allocate(sizes: Mapping[str, int], quota: int) -> dict[str, int]:
    """Split ``quota`` over strata in proportion to the square root of their size.

    Every stratum gets at least one and at most half its size, because both splits need it.
    """
    capacity = {name: size // 2 for name, size in sizes.items() if size >= 2}
    if sum(capacity.values()) < quota or len(capacity) > quota:
        raise ValueError(
            f"cannot draw {quota} per split from strata of sizes {dict(sorted(sizes.items()))}"
        )
    allocation = dict.fromkeys(capacity, 1)
    for _ in range(quota - len(allocation)):
        # Highest averages: the next sample goes to the most under-represented stratum.
        open_names = [name for name in allocation if allocation[name] < capacity[name]]
        chosen = max(
            sorted(open_names),
            key=lambda name: math.sqrt(sizes[name]) / (allocation[name] + 0.5),
        )
        allocation[chosen] += 1
    return allocation


def draw(
    task: str,
    candidates: Iterable[Candidate],
    quotas: Mapping[str, int],
    owners: dict[str, str],
    seed: int = SEED,
) -> tuple[dict[str, dict[int, str]], dict[str, int]]:
    """Draw both splits for one task.

    Returns ``{split: {id: stratum}}`` and the population of every stratum. ``owners`` records
    which split holds each key and is shared between tasks, so no key crosses the split.
    """
    by_domain: dict[str, list[Candidate]] = {}
    for candidate in candidates:
        by_domain.setdefault(candidate.domain, []).append(candidate)
    samples: dict[str, dict[int, str]] = {split: {} for split in SPLITS}
    population: dict[str, int] = {}
    for domain, quota in quotas.items():
        members = by_domain.get(domain, [])
        cell_sizes: dict[str, int] = {}
        for member in members:
            cell_sizes[member.cell] = cell_sizes.get(member.cell, 0) + 1
        stratum_of = pool_small_cells(cell_sizes, quota)
        strata: dict[str, list[Candidate]] = {}
        for member in members:
            strata.setdefault(f"{domain}|{stratum_of[member.cell]}", []).append(member)
        if not strata:
            raise ValueError(f"{task}: no candidates for stratum {domain!r}")
        sizes = {name: len(rows) for name, rows in strata.items()}
        population.update(sizes)
        for stratum, wanted in sorted(allocate(sizes, quota).items()):
            _fill(task, stratum, strata[stratum], wanted, samples, owners, seed)
    return samples, population


def _fill(
    task: str,
    stratum: str,
    members: Sequence[Candidate],
    wanted: int,
    samples: dict[str, dict[int, str]],
    owners: dict[str, str],
    seed: int,
) -> None:
    taken = dict.fromkeys(SPLITS, 0)
    for candidate in sorted(members, key=lambda c: rank(task, c.id, seed)):
        open_splits = [
            split
            for split in SPLITS
            if taken[split] < wanted
            and all(owners.get(key, split) == split for key in candidate.keys)
        ]
        if not open_splits:
            continue
        split = min(open_splits, key=lambda name: taken[name])
        samples[split][candidate.id] = stratum
        taken[split] += 1
        owners.update(dict.fromkeys(candidate.keys, split))
        if all(count == wanted for count in taken.values()):
            return
    raise ValueError(f"{task}: stratum {stratum!r} lacks samples, got {taken} of {wanted} each")


def skill_candidates(connection: duckdb.DuckDBPyConnection) -> list[Candidate]:
    """Technology postings with text: IT industry, or a title that names a Data/AI job."""
    rows = connection.execute(
        r"""
        select p.id, p.year, p.source_group, p.company_key, p.content_md5, p.job_title,
               p.is_it_industry
        from stg_postings as p
        inner join stg_tech_text as t using (id)
        where regexp_matches(coalesce(t.job_description, '') || coalesce(t.requirements, ''),
                             '\p{L}')
        order by p.id
        """
    ).fetchall()
    candidates: list[Candidate] = []
    seen_content: set[str] = set()
    for identifier, year, group, company, content, title, is_it in rows:
        data_title = title_family(title or "") is not None
        if not (data_title or is_it) or content in seen_content:
            continue
        seen_content.add(content)
        keys = [f"id:{identifier}", f"content:{content}", f"title:{normalize_title(title or '')}"]
        if company:
            keys.append(f"company:{company}")
        domain = "data_title" if data_title else "it_industry"
        candidates.append(Candidate(identifier, domain, f"{year}|{group}", tuple(keys)))
    return candidates


def role_candidates(connection: duckdb.DuckDBPyConnection) -> list[Candidate]:
    """One candidate per distinct title, represented by its lowest id."""
    rows = connection.execute(
        """
        select id, year, source_group, content_md5, job_title, is_it_industry,
               has_data_ai_title_hint
        from stg_postings
        where trim(coalesce(job_title, '')) <> ''
        order by id
        """
    ).fetchall()
    candidates: list[Candidate] = []
    seen: set[str] = set()
    for identifier, year, group, content, title, is_it, has_hint in rows:
        key = normalize_title(title)
        if not key or key in seen:
            continue
        seen.add(key)
        domain = title_family(title) or ("near" if has_hint else "it" if is_it else "other")
        keys = (f"id:{identifier}", f"content:{content}", f"title:{key}")
        candidates.append(Candidate(identifier, domain, f"{year}|{group}", keys))
    return candidates


def _value_candidates(
    connection: duckdb.DuckDBPyConnection,
    task: str,
    column: str,
    describe: Callable[[str, int, str], tuple[str, str]],
) -> list[Candidate]:
    """One candidate per distinct non-empty value of ``column``."""
    rows = connection.execute(
        f"""
        select min_by(id, id), min_by(year, id), min_by(source_group, id), {column}
        from stg_postings
        where trim(coalesce({column}, '')) <> ''
        group by {column}
        order by 1
        """
    ).fetchall()
    candidates: list[Candidate] = []
    seen: set[str] = set()
    for identifier, year, group, value in rows:
        key = normalize_value(value)
        if key in seen:
            continue
        seen.add(key)
        domain, cell = describe(value, year, group)
        keys = (f"id:{identifier}", f"{task}:{key}")
        candidates.append(Candidate(identifier, domain, cell, keys))
    return candidates


def salary_candidates(connection: duckdb.DuckDBPyConnection) -> list[Candidate]:
    # Cells are spellings rather than years, so that rare spellings are drawn too.
    return _value_candidates(
        connection,
        "salary",
        "salary",
        lambda value, _year, group: (salary_form(value), f"{group}|{salary_shape(value)}"),
    )


def province_candidates(connection: duckdb.DuckDBPyConnection) -> list[Candidate]:
    return _value_candidates(
        connection,
        "provinces",
        "location",
        lambda value, year, group: (address_form(value), f"{year}|{group}"),
    )


BUILDERS: Mapping[str, Callable[[duckdb.DuckDBPyConnection], list[Candidate]]] = {
    "skills": skill_candidates,
    "roles": role_candidates,
    "salary": salary_candidates,
    "provinces": province_candidates,
}


def build_plans(connection: duckdb.DuckDBPyConnection, seed: int = SEED) -> dict[str, dict]:
    owners: dict[str, str] = {}
    plans: dict[str, dict] = {split: {"seed": seed, "tasks": {}} for split in SPLITS}
    # Titles are the scarcest pool (some Data/AI families are tiny), so they are drawn first.
    for task in ("roles", "skills", "salary", "provinces"):
        samples, population = draw(
            task, BUILDERS[task](connection), QUOTAS[task], owners, seed=seed
        )
        for split in SPLITS:
            strata = list(samples[split].values())
            plans[split]["tasks"][task] = {
                "strata": {
                    name: {"population": size, "sampled": strata.count(name)}
                    for name, size in sorted(population.items())
                },
                "samples": {str(key): value for key, value in sorted(samples[split].items())},
            }
    return plans


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def plan_path(split: str, root: Path = LABELS_DIR) -> Path:
    return root / split / "plan.json"


def labels_path(split: str, task: str, root: Path = LABELS_DIR) -> Path:
    if split not in SPLITS or task not in TASKS:
        raise ValueError(f"unknown split or task: {split!r}, {task!r}")
    return root / split / f"{task}.jsonl"


def load_plan(split: str, root: Path = LABELS_DIR) -> dict:
    return json.loads(plan_path(split, root).read_text(encoding="utf-8"))


def load_labels(split: str, task: str, root: Path = LABELS_DIR) -> list[dict]:
    text = labels_path(split, task, root).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def save_labels(split: str, task: str, rows: Iterable[Mapping], root: Path = LABELS_DIR) -> None:
    """Write the labels ordered by id, replacing the file in one step."""
    ordered = sorted(rows, key=lambda row: row["id"])
    path = labels_path(split, task, root)
    temporary = path.with_suffix(".tmp")
    _write(temporary, "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ordered))
    temporary.replace(path)


def load_content(ids: Iterable[int], raw_file: Path | None = None) -> dict[int, dict[str, str]]:
    """Read the postings behind some ids from the raw file, phone numbers masked."""
    wanted = sorted(set(ids))
    source = raw_file or config.RAW_DIR / config.POSTINGS_FILE.filename
    fields = ("job_title", "salary", "location", "job_description", "requirements")
    with duckdb.connect(config={"memory_limit": "1GB", "threads": 2}) as connection:
        rows = connection.execute(
            f"select id, {', '.join(fields)} from read_parquet(?) "
            "where id in (select unnest(?::bigint[]))",
            [str(source), wanted],
        ).fetchall()
    content = {
        row[0]: {
            name: mask_phones(value or "") for name, value in zip(fields, row[1:], strict=True)
        }
        for row in rows
    }
    missing = [identifier for identifier in wanted if identifier not in content]
    if missing:
        raise ValueError(f"{len(missing)} sampled ids are not in {source.name}")
    return content


def main() -> None:
    path = config.warehouse_path()
    with duckdb.connect(str(path), read_only=True) as connection:
        connection.execute("set memory_limit='1GB'; set threads=2")
        plans = build_plans(connection)
    for split, plan in plans.items():
        _write(plan_path(split), json.dumps(plan, ensure_ascii=False, indent=1) + "\n")
        for task in TASKS:
            strata = plan["tasks"][task]["strata"]
            total = sum(row["sampled"] for row in strata.values())
            print(f"{split} {task}: {total} sampled from {len(strata)} strata")


if __name__ == "__main__":
    main()
