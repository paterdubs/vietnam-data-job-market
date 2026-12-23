"""Download the source files into ``data/raw`` and check them against the control numbers.

A download is written to a temporary file next to its destination and renamed only after it
passed its checks, so the destination never holds a partial or rejected file.
"""

import hashlib
import json
import os
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import partial
from http.client import HTTPException
from pathlib import Path
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import duckdb
import pyarrow
import pyarrow.parquet

from vnjobs import VnjobsError, config

Check = Callable[[Path], None]

_RETRIED_STATUSES = frozenset({408, 429})

_VIETJOBS_COUNT_QUERY = """
select
    count(*) as row_count,
    count(*) - count(distinct (
        md5(coalesce(job_title, '')),
        md5(coalesce(description, '')),
        md5(coalesce(requirements_text, ''))
    )) as duplicate_count
from read_csv(?, header = true, delim = ',', quote = '"', escape = '"', all_varchar = true)
"""


class _TransientError(Exception):
    """A network failure that another attempt may not hit."""


def run() -> None:
    """Make sure every source file is present in the raw folder and usable."""
    directory = config.RAW_DIR
    try:
        directory.mkdir(parents=True, exist_ok=True)
        ensure_pinned_file(
            config.POSTINGS_FILE,
            directory,
            partial(check_postings, source=config.POSTINGS_FILE),
        )
        ensure_pinned_file(
            config.VIETJOBS_FILE,
            directory,
            partial(
                check_vietjobs,
                source=config.VIETJOBS_FILE,
                duplicate_rows=config.VIETJOBS_DUPLICATE_ROWS,
            ),
        )
        ensure_cpi_file(directory)
    except OSError as error:
        raise VnjobsError(f"cannot access the raw data files: {error}") from error


def ensure_pinned_file(source: config.SourceFile, directory: Path, check: Check) -> None:
    """Keep or download one file whose content is pinned by SHA-256.

    A file with another checksum is tolerated, with a warning, only if it passes ``check``.
    """
    target = directory / source.filename
    local_is_usable = False
    if target.exists():
        if _sha256(target) == source.sha256:
            check(target)
            print(f"ingest: {source.filename} is up to date ({source.rows} rows)")
            return
        _warn(f"{source.filename} differs from the pinned SHA-256, downloading the pinned file")
        try:
            check(target)
            local_is_usable = True
        except VnjobsError as error:
            _warn(f"the local file is unusable: {error}")

    try:
        with _downloaded(source.url, target) as (temporary, digest):
            check(temporary)
            if digest != source.sha256:
                if local_is_usable:
                    _warn(f"the download differs too, keeping the local {source.filename}")
                    return
                _warn(f"downloaded {source.filename} differs from the pinned SHA-256")
            os.replace(temporary, target)
    except VnjobsError as error:
        if not local_is_usable:
            raise
        _warn(f"keeping the local {source.filename} with a different SHA-256: {error}")
        return
    print(f"ingest: downloaded {source.filename} ({source.rows} rows)")


def ensure_cpi_file(directory: Path) -> None:
    """Keep a valid inflation file, so that reruns give the same result, or download one."""
    target = directory / config.CPI_FILENAME
    if target.exists():
        try:
            check_cpi(target)
            print(f"ingest: {target.name} is present")
            return
        except VnjobsError as error:
            _warn(f"downloading again, the local file is unusable: {error}")

    with _downloaded(config.CPI_URL, target) as (temporary, _):
        check_cpi(temporary)
        os.replace(temporary, target)
    print(f"ingest: downloaded {target.name}")


def check_postings(path: Path, source: config.SourceFile) -> None:
    try:
        rows = pyarrow.parquet.read_metadata(path).num_rows
    except (pyarrow.ArrowException, OSError) as error:
        raise VnjobsError(f"{source.filename} is not a readable Parquet file: {error}") from error
    _expect(source.filename, "rows", rows, source.rows)


def check_vietjobs(path: Path, source: config.SourceFile, duplicate_rows: int) -> None:
    """Check the row count and the rows repeating (job_title, description, requirements_text)."""
    spill_directory = config.WORK_DIR / "duckdb_tmp"
    spill_directory.parent.mkdir(parents=True, exist_ok=True)
    limits = {
        "memory_limit": config.DUCKDB_MEMORY_LIMIT,
        "threads": config.DUCKDB_THREADS,
        "temp_directory": str(spill_directory),
    }
    try:
        with duckdb.connect(config=limits) as connection:
            rows, duplicates = connection.execute(_VIETJOBS_COUNT_QUERY, [str(path)]).fetchone()
    except duckdb.Error as error:
        raise VnjobsError(f"{source.filename} is not a readable CSV file: {error}") from error
    _expect(source.filename, "rows", rows, source.rows)
    _expect(source.filename, "duplicate rows", duplicates, duplicate_rows)


def check_cpi(path: Path) -> None:
    """Check that the World Bank response has a number for every required year."""
    name = config.CPI_FILENAME
    try:
        _, records = json.loads(path.read_text(encoding="utf-8-sig"))
        years = {
            int(record["date"])
            for record in records
            if record["indicator"]["id"] == config.CPI_INDICATOR
            and record["countryiso3code"] == config.CPI_COUNTRY
            and type(record["value"]) in (int, float)
        }
    except (ValueError, TypeError, KeyError) as error:
        raise VnjobsError(f"{name} is not a World Bank indicator response: {error!r}") from error
    missing = sorted(set(config.CPI_REQUIRED_YEARS) - years)
    if missing:
        raise VnjobsError(f"{name} has no inflation value for {', '.join(map(str, missing))}")


def _expect(filename: str, what: str, found: int, expected: int) -> None:
    if found != expected:
        raise VnjobsError(f"{filename}: expected {expected} {what}, found {found}")


def _warn(message: str) -> None:
    print(f"ingest: warning: {message}", file=sys.stderr)


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def _downloaded(url: str, target: Path) -> Iterator[tuple[Path, str]]:
    """Yield a temporary copy of ``url`` and its SHA-256, removing the copy afterwards."""
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".part")
    os.close(handle)
    temporary = Path(name)
    try:
        yield temporary, _fetch_with_retries(url, temporary)
    finally:  # also runs on Ctrl+C
        temporary.unlink(missing_ok=True)


def _fetch_with_retries(url: str, destination: Path) -> str:
    for attempt in range(1, config.DOWNLOAD_ATTEMPTS + 1):
        print(f"ingest: downloading {url} (attempt {attempt}/{config.DOWNLOAD_ATTEMPTS})")
        try:
            return _fetch(url, destination)
        except _TransientError as error:
            if attempt == config.DOWNLOAD_ATTEMPTS:
                raise VnjobsError(
                    f"cannot download {url} after {attempt} attempts, "
                    f"check the network connection: {error}"
                ) from error
            _warn(f"download failed, retrying: {error}")
            sleep(config.DOWNLOAD_BACKOFF_SECONDS * 2 ** (attempt - 1))
    raise VnjobsError("DOWNLOAD_ATTEMPTS must be at least 1")


@contextmanager
def _network_errors(url: str) -> Iterator[None]:
    """Sort network failures into those worth retrying and those that are final."""
    try:
        yield
    except HTTPError as error:
        error.close()
        if error.code in _RETRIED_STATUSES or error.code >= 500:
            raise _TransientError(f"HTTP {error.code} {error.reason}") from error
        raise VnjobsError(f"cannot download {url}: HTTP {error.code} {error.reason}") from error
    except (OSError, HTTPException) as error:
        raise _TransientError(str(error) or type(error).__name__) from error


def _fetch(url: str, destination: Path) -> str:
    """Stream ``url`` into ``destination`` and return the SHA-256 of what was written."""
    request = Request(url, headers={"User-Agent": config.DOWNLOAD_USER_AGENT})
    digest = hashlib.sha256()
    received = 0
    with _network_errors(url):
        response = urlopen(request, timeout=config.DOWNLOAD_TIMEOUT_SECONDS)
    with response, destination.open("wb") as output:
        while True:
            # Only the read is a network operation: a full disk must not be retried.
            with _network_errors(url):
                chunk = response.read(config.DOWNLOAD_CHUNK_BYTES)
            if not chunk:
                break
            output.write(chunk)
            digest.update(chunk)
            received += len(chunk)
    # http.client ends a cut-off body silently when it is read in chunks.
    expected = response.headers.get("Content-Length")
    if expected is not None and received != int(expected):
        raise _TransientError(f"received {received} of {expected} bytes")
    return digest.hexdigest()
