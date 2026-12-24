"""The steps of the continuous integration that are more than one existing command.

uv run python scripts/ci.py data                 # nothing private is committed under data/
uv run python scripts/ci.py warehouse            # dbt build on the made-up fixture
uv run python scripts/ci.py test-files GROUP     # the test files of one parallel job
uv run python scripts/ci.py no-skips REPORT.xml  # fail if a test was skipped
"""

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from collections.abc import Iterable, Mapping
from pathlib import Path

from vnjobs import VnjobsError, build, config
from vnjobs.export import checks, tables

# The slow test files, spread so that the jobs take about the same time. Every other test file
# belongs to the last group, so a new file cannot be left out.
TEST_GROUPS: Mapping[str, tuple[str, ...]] = {
    "model-app": (
        "test_salary_model.py",
        "test_export.py",
        "test_app.py",
        "test_app_tools.py",
    ),
    "warehouse": ("test_marts.py", "test_pipeline.py"),
}
REST_GROUP = "rest"

# Files that are only known by their git blob id, so that this check never has to read them.
# The test labels are locked: any change to them has to show up here.
PINNED_FILES: Mapping[str, str] = {
    "data/labels/dev/plan.json": "5a5cbd83d4f38776aacc0cc6dac600c6f0406507",
    "data/labels/test/plan.json": "4e910a709e6a099a1560930c3f9d3fdd38a8d515",
    "data/labels/test/provinces.jsonl": "55b5a9402f11f79defe7f9e7d0ce82069f4cf764",
    "data/labels/test/roles.jsonl": "4d3ea0d6f2b2e2d2edb5c0139bab0e6c99115b81",
    "data/labels/test/roles.reviewed.jsonl": "a9d2fdf416da624a4f2f627ae869df1829eefc1f",
    "data/labels/test/salary.jsonl": "35a377dccf6bc61d355d75379b5766a26dbf3dbd",
    "data/labels/test/skills.jsonl": "7985490abe0966889e0e5170aa1e5d7dc5582896",
    "data/labels/test/skills.reviewed.jsonl": "03beb32076cdbadf01163f13641209c177451fc7",
}

_COMMON_KEYS = {"id", "labeler", "reviewed"}
# The development labels may be edited, so they are read: these keys and short values only.
LABEL_KEYS: Mapping[str, frozenset[str]] = {
    f"data/labels/dev/{task}.jsonl": frozenset(_COMMON_KEYS | keys)
    for task, keys in {
        "provinces": {"provinces", "province", "old_provinces"},
        "roles": {"role"},
        "salary": {"min", "max", "currency", "period", "is_one_sided", "status"},
        "skills": {"skills", "extra_skills"},
    }.items()
}

PUBLISHED_PREFIX = "data/published/"
PRIVATE_FOLDERS = ("data/raw/", "data/interim/", "data/work/")
PRIVATE_SUFFIXES = (".duckdb", ".duckdb.wal", ".parquet")


def test_files(group: str, folder: Path) -> list[Path]:
    """The test files of one group; together the groups hold every test file once."""
    every = sorted(folder.glob("test_*.py"))
    if group == REST_GROUP:
        named = {name for names in TEST_GROUPS.values() for name in names}
        return [path for path in every if path.name not in named]
    wanted = set(TEST_GROUPS[group])
    found = [path for path in every if path.name in wanted]
    missing = wanted - {path.name for path in found}
    if missing:
        raise VnjobsError(f"group {group} names test files that are gone: {sorted(missing)}")
    return found


def skipped_tests(report: Path) -> list[str]:
    """Names of the skipped tests in a JUnit report; an empty report is an error."""
    cases = list(ElementTree.parse(report).getroot().iter("testcase"))
    if not cases:
        raise VnjobsError(f"{report} lists no test")
    return [
        f"{case.get('classname')}::{case.get('name')}"
        for case in cases
        if case.find("skipped") is not None
    ]


def tracked_files(root: Path) -> dict[str, str]:
    """Every file in the git index with its blob id."""
    listing = subprocess.run(
        ["git", "ls-files", "--stage", "-z"],
        cwd=root,
        capture_output=True,
        check=True,
        encoding="utf-8",
    ).stdout
    files = {}
    for entry in filter(None, listing.split("\0")):
        meta, path = entry.split("\t", 1)
        files[path] = meta.split()[1]
    return files


def _keys_and_texts(value: object) -> Iterable[tuple[str, str]]:
    """``("key", name)`` for every key and ``("text", value)`` for every string."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield "key", key
            yield from _keys_and_texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from _keys_and_texts(item)
    elif isinstance(value, str):
        yield "text", value


def _label_problem(path: Path, name: str, allowed: frozenset[str]) -> str | None:
    """Why a label file may hold posting content, without repeating the content."""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            for kind, text in _keys_and_texts(json.loads(line)):
                if kind == "key" and text not in allowed:
                    return f"{name} line {number}: a key that labels do not have"
                if len(text) > checks.MAX_TEXT_LENGTH:
                    return f"{name} line {number}: a long text"
                checks._scan_text(name, "label", text)
        except json.JSONDecodeError:
            return f"{name} line {number}: not JSON"
        except VnjobsError as error:
            return f"{name} line {number}: {error}"
    return None


def _file_problem(root: Path, name: str, blob: str) -> str | None:
    if name.startswith(PRIVATE_FOLDERS):
        return f"{name}: this folder is never committed"
    published = name.startswith(PUBLISHED_PREFIX)
    if published and name.removeprefix(PUBLISHED_PREFIX) in tables.published_files():
        return None
    if name.endswith(PRIVATE_SUFFIXES):
        return f"{name}: a data file outside the published list"
    if not name.startswith("data/"):
        return None
    if name in PINNED_FILES:
        return None if blob == PINNED_FILES[name] else f"{name}: a pinned file has changed"
    if name in LABEL_KEYS:
        return _label_problem(root / name, name, LABEL_KEYS[name])
    return f"{name}: not a file that may be committed under data/"


def data_problems(root: Path) -> list[str]:
    """Everything committed that must not be, and a published folder that fails its checks."""
    found = (_file_problem(root, name, blob) for name, blob in tracked_files(root).items())
    problems = [problem for problem in found if problem]
    try:
        checks.check_published(root / "data" / "published")
    except VnjobsError as error:
        problems.append(str(error))
    return problems


def build_fixture_warehouse() -> None:
    """``vnjobs build`` on made-up postings, with their control numbers instead of the real ones."""
    raw_dir = config.raw_dir()
    if raw_dir == config.RAW_DIR or config.warehouse_path() == config.DEFAULT_WAREHOUSE:
        raise VnjobsError(
            f"set {config.RAW_ENV_VAR}, {config.WAREHOUSE_ENV_VAR} and {config.INTERIM_ENV_VAR} "
            "to a scratch folder, so that the real data is not overwritten"
        )
    sys.path.insert(0, str(config.PROJECT_ROOT / "tests"))
    from conftest import MADE_UP_CPI
    from fixtures.build import FIXTURE_DIR, write_fixtures

    expected = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))
    write_fixtures(raw_dir)
    (raw_dir / config.CPI_FILENAME).write_text(json.dumps(MADE_UP_CPI), encoding="utf-8")
    config.ensure_work_dirs()
    build.run({"control_counts": expected["totals"]["by_year"]})


def _run(arguments: argparse.Namespace) -> list[str]:
    """Run one command and return the problems that make it fail."""
    root = config.PROJECT_ROOT
    if arguments.command == "data":
        return data_problems(root)
    if arguments.command == "warehouse":
        build_fixture_warehouse()
    elif arguments.command == "test-files":
        for path in test_files(arguments.group, root / "tests"):
            print(path.relative_to(root).as_posix())
    else:
        return [f"skipped: {name}" for name in skipped_tests(arguments.report)]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Steps of the continuous integration.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("data")
    commands.add_parser("warehouse")
    commands.add_parser("test-files").add_argument("group", choices=[*TEST_GROUPS, REST_GROUP])
    commands.add_parser("no-skips").add_argument("report", type=Path)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        problems = _run(parser.parse_args(argv))
    except VnjobsError as error:
        problems = [str(error)]
    for problem in problems:
        print(f"ci: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
