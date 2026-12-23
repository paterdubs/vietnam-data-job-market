import csv
import hashlib
import io
import json
import threading
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pyarrow
import pyarrow.parquet
import pytest

from vnjobs import VnjobsError, cli, config, ingest

# Three rows, one repeating (job_title, description, requirements_text); an empty value and a
# line break inside a cell exercise the CSV reader.
CSV_ROWS = [
    ("1", "Analyst", "line one\nline two, with a comma", ""),
    ("2", "Analyst", "line one\nline two, with a comma", ""),
    ("3", "Engineer", 'quoted "word"', "SQL"),
]


def parquet_bytes(rows: int) -> bytes:
    buffer = io.BytesIO()
    pyarrow.parquet.write_table(pyarrow.table({"id": list(range(rows))}), buffer)
    return buffer.getvalue()


def csv_bytes(rows=CSV_ROWS) -> bytes:
    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(["id", "job_title", "description", "requirements_text"])
    writer.writerows(rows)
    return text.getvalue().encode("utf-8")


def cpi_bytes(years=(2021, 2022, 2023, 2024, 2025), value: object = 3.1) -> bytes:
    records = [
        {
            "indicator": {"id": "FP.CPI.TOTL.ZG"},
            "countryiso3code": "VNM",
            "date": str(year),
            "value": value,
        }
        for year in years
    ]
    return json.dumps([{"page": 1}, records]).encode("utf-8")


def ok(body: bytes) -> dict:
    return {"status": 200, "body": body}


def cut_off(body: bytes) -> dict:
    return {"status": 200, "body": body[: len(body) // 2], "length": len(body)}


def status(code: int) -> dict:
    return {"status": code, "body": b"error"}


class Server:
    """Serve scripted responses; the last response of a path repeats."""

    def __init__(self):
        self.routes: dict[str, list[dict]] = {}
        self.requests: list[tuple[str, str]] = []
        self.release = threading.Event()
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                server.requests.append((self.path, self.headers["User-Agent"]))
                queue = server.routes[self.path]
                reply = queue.pop(0) if len(queue) > 1 else queue[0]
                if reply.get("stall"):
                    server.release.wait(5)
                    return
                self.send_response(reply["status"])
                self.send_header("Content-Length", str(reply.get("length", len(reply["body"]))))
                self.end_headers()
                self.wfile.write(reply["body"])

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.http.server_port}{path}"

    def paths(self) -> list[str]:
        return [path for path, _ in self.requests]


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    running = Server()
    yield running
    running.release.set()
    running.http.shutdown()
    running.http.server_close()


@pytest.fixture(autouse=True)
def delays(monkeypatch):
    """Record the retry pauses instead of waiting for them."""
    recorded: list[float] = []
    monkeypatch.setattr(ingest, "sleep", recorded.append)
    return recorded


@pytest.fixture(autouse=True)
def work_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "WORK_DIR", tmp_path / "work")


@pytest.fixture
def raw(tmp_path):
    directory = tmp_path / "raw"
    directory.mkdir()
    return directory


GOOD = parquet_bytes(3)


def source(server, content: bytes = GOOD, rows: int = 3) -> config.SourceFile:
    return config.SourceFile(
        "data.parquet", hashlib.sha256(content).hexdigest(), rows, server.url("/data")
    )


def ensure(pinned: config.SourceFile, directory) -> None:
    ingest.ensure_pinned_file(pinned, directory, partial(ingest.check_postings, source=pinned))


def files(directory) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in directory.iterdir()}


def test_missing_file_is_downloaded(server, raw):
    server.routes["/data"] = [ok(GOOD)]

    ensure(source(server), raw)

    assert files(raw) == {"data.parquet": GOOD}
    assert server.requests == [("/data", "vnjobs/0.1")]


def test_matching_file_is_skipped_and_reruns_change_nothing(server, raw, capsys):
    server.routes["/data"] = [ok(GOOD)]
    ensure(source(server), raw)
    modified = (raw / "data.parquet").stat().st_mtime_ns

    ensure(source(server), raw)

    assert server.paths() == ["/data"]
    assert (raw / "data.parquet").stat().st_mtime_ns == modified
    assert files(raw) == {"data.parquet": GOOD}
    assert "up to date" in capsys.readouterr().out


@pytest.mark.parametrize("failure", [cut_off(GOOD), status(429), status(503)])
def test_transient_failure_is_retried(server, raw, delays, failure):
    server.routes["/data"] = [failure, ok(GOOD)]

    ensure(source(server), raw)

    assert files(raw) == {"data.parquet": GOOD}
    assert server.paths() == ["/data", "/data"]
    assert delays == [2.0]


def test_stalled_connection_times_out_and_is_retried(server, raw, monkeypatch):
    monkeypatch.setattr(config, "DOWNLOAD_TIMEOUT_SECONDS", 0.3)
    server.routes["/data"] = [{"stall": True}, ok(GOOD)]

    ensure(source(server), raw)

    assert files(raw) == {"data.parquet": GOOD}


def test_exhausted_retries_raise_and_leave_no_file(server, raw, delays):
    server.routes["/data"] = [cut_off(GOOD)]

    with pytest.raises(VnjobsError, match="after 4 attempts.*network"):
        ensure(source(server), raw)

    assert files(raw) == {}
    assert delays == [2.0, 4.0, 8.0]


def test_no_network_is_reported_clearly(server, raw, monkeypatch):
    monkeypatch.setattr(config, "DOWNLOAD_ATTEMPTS", 2)  # Windows is slow to refuse
    pinned = source(server)
    server.http.shutdown()
    server.http.server_close()

    with pytest.raises(VnjobsError, match="cannot download http://127.0.0.1"):
        ensure(pinned, raw)

    assert files(raw) == {}


def test_not_found_is_not_retried(server, raw, delays):
    server.routes["/data"] = [status(404)]

    with pytest.raises(VnjobsError, match="HTTP 404"):
        ensure(source(server), raw)

    assert server.paths() == ["/data"]
    assert delays == []
    assert files(raw) == {}


def test_interrupted_download_removes_the_temporary_file(raw, server, monkeypatch):
    def interrupt(url, destination):
        destination.write_bytes(b"partial")
        raise KeyboardInterrupt

    monkeypatch.setattr(ingest, "_fetch", interrupt)

    with pytest.raises(KeyboardInterrupt):
        ensure(source(server), raw)

    assert files(raw) == {}


@pytest.mark.parametrize("reply", [ok(b"<html>not parquet</html>"), ok(parquet_bytes(2))])
def test_rejected_download_does_not_replace_the_existing_file(server, raw, reply):
    (raw / "data.parquet").write_bytes(b"old content")
    server.routes["/data"] = [reply]

    with pytest.raises(VnjobsError):
        ensure(source(server), raw)

    assert files(raw) == {"data.parquet": b"old content"}


def test_changed_local_file_is_replaced_by_the_pinned_one(server, raw):
    (raw / "data.parquet").write_bytes(b"damaged")
    server.routes["/data"] = [ok(GOOD)]

    ensure(source(server), raw)

    assert files(raw) == {"data.parquet": GOOD}


@pytest.mark.parametrize("reply", [status(404), ok(parquet_bytes(2)), cut_off(GOOD)])
def test_usable_local_file_with_another_checksum_is_kept(server, raw, capsys, reply):
    (raw / "data.parquet").write_bytes(GOOD)
    server.routes["/data"] = [reply]

    ensure(source(server, content=b"something else"), raw)

    assert files(raw) == {"data.parquet": GOOD}
    assert "warning: keeping the local data.parquet" in capsys.readouterr().err


@pytest.mark.parametrize("has_local_file", [True, False])
def test_other_checksum_with_the_right_rows_only_warns(server, raw, capsys, has_local_file):
    if has_local_file:
        (raw / "data.parquet").write_bytes(GOOD)
    server.routes["/data"] = [ok(GOOD)]

    ensure(source(server, content=b"something else"), raw)

    assert files(raw) == {"data.parquet": GOOD}
    assert "differs" in capsys.readouterr().err


def test_matching_checksum_with_wrong_row_count_stops(server, raw):
    (raw / "data.parquet").write_bytes(GOOD)

    with pytest.raises(VnjobsError, match="expected 4 rows, found 3"):
        ensure(source(server, rows=4), raw)


def vietjobs_source(rows: int = 3) -> config.SourceFile:
    return config.SourceFile("jobs.csv", "0" * 64, rows, "unused")


def test_csv_rows_and_duplicates_are_counted_across_line_breaks(tmp_path):
    path = tmp_path / "jobs.csv"
    path.write_bytes(csv_bytes())

    ingest.check_vietjobs(path, vietjobs_source(), duplicate_rows=1)


@pytest.mark.parametrize(
    ("rows", "duplicates", "message"),
    [(4, 1, "expected 4 rows, found 3"), (3, 0, "expected 0 duplicate rows, found 1")],
)
def test_csv_control_number_mismatch_stops(tmp_path, rows, duplicates, message):
    path = tmp_path / "jobs.csv"
    path.write_bytes(csv_bytes())

    with pytest.raises(VnjobsError, match=message):
        ingest.check_vietjobs(path, vietjobs_source(rows), duplicate_rows=duplicates)


def test_csv_without_the_expected_columns_is_rejected(tmp_path):
    path = tmp_path / "jobs.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8")

    with pytest.raises(VnjobsError, match="not a readable CSV"):
        ingest.check_vietjobs(path, vietjobs_source(), duplicate_rows=0)


def test_valid_inflation_file_is_kept_without_a_request(server, raw, monkeypatch):
    monkeypatch.setattr(config, "CPI_URL", server.url("/cpi"))
    content = cpi_bytes()
    (raw / "cpi_vnm.json").write_bytes(content)

    ingest.ensure_cpi_file(raw)

    assert server.requests == []
    assert files(raw) == {"cpi_vnm.json": content}


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (cpi_bytes(years=(2022, 2023, 2025)), "no inflation value for 2024"),
        (cpi_bytes(value=None), "no inflation value for 2022, 2023, 2024, 2025"),
        (b'[{"message": "invalid value"}]', "not a World Bank"),
        (b"<html></html>", "not a World Bank"),
    ],
)
def test_bad_inflation_response_is_not_saved(server, raw, monkeypatch, content, message):
    monkeypatch.setattr(config, "CPI_URL", server.url("/cpi"))
    server.routes["/cpi"] = [ok(content)]

    with pytest.raises(VnjobsError, match=message):
        ingest.ensure_cpi_file(raw)

    assert files(raw) == {}


def test_unusable_inflation_file_is_downloaded_again(server, raw, monkeypatch):
    monkeypatch.setattr(config, "CPI_URL", server.url("/cpi"))
    (raw / "cpi_vnm.json").write_bytes(b"{")
    server.routes["/cpi"] = [ok(cpi_bytes())]

    ingest.ensure_cpi_file(raw)

    assert files(raw) == {"cpi_vnm.json": cpi_bytes()}


@pytest.fixture
def small_sources(server, monkeypatch, tmp_path):
    """Point the whole command at small files served locally."""
    vietjobs = csv_bytes()
    server.routes["/data"] = [ok(GOOD)]
    server.routes["/jobs"] = [ok(vietjobs)]
    server.routes["/cpi"] = [ok(cpi_bytes())]
    directory = tmp_path / "downloads" / "raw"
    monkeypatch.setattr(config, "RAW_DIR", directory)
    monkeypatch.setattr(config, "POSTINGS_FILE", source(server))
    digest = hashlib.sha256(vietjobs).hexdigest()
    monkeypatch.setattr(
        config, "VIETJOBS_FILE", config.SourceFile("jobs.csv", digest, 3, server.url("/jobs"))
    )
    monkeypatch.setattr(config, "VIETJOBS_DUPLICATE_ROWS", 1)
    monkeypatch.setattr(config, "CPI_URL", server.url("/cpi"))
    monkeypatch.setenv("VNJOBS_DB", str(tmp_path / "warehouse.duckdb"))
    return directory


def test_command_downloads_everything_once(server, small_sources):
    assert cli.main(["ingest"]) == 0
    first = files(small_sources)
    assert cli.main(["ingest"]) == 0

    assert sorted(first) == ["cpi_vnm.json", "data.parquet", "jobs.csv"]
    assert files(small_sources) == first
    assert server.paths() == ["/data", "/jobs", "/cpi"]


def test_command_reports_a_failure_as_one_line(server, small_sources, capsys):
    server.routes["/data"] = [status(404)]

    assert cli.main(["ingest"]) == 1

    error = capsys.readouterr().err
    assert error.startswith("vnjobs ingest: error: cannot download")
    assert error.count("\n") == 1


def test_command_reports_a_file_system_failure(server, small_sources):
    small_sources.parent.mkdir(parents=True)
    small_sources.write_text("a file where the folder should be", encoding="utf-8")

    with pytest.raises(VnjobsError, match="cannot access the raw data files"):
        ingest.run()
