import io
import sys

import pytest

from vnjobs import VnjobsError, build, cli, config

COMMANDS = ("ingest", "build", "check", "train", "export", "all")


@pytest.fixture
def calls(monkeypatch):
    """Replace every handler with a recorder, so no test runs or depends on a real step."""
    recorded: list[str] = []
    for name in cli.PIPELINE:
        monkeypatch.setitem(cli.HANDLERS, name, lambda name=name: recorded.append(name))
    return recorded


@pytest.fixture(autouse=True)
def isolated_data_dirs(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "WORK_DIR", tmp_path / "data" / "work")
    monkeypatch.setenv("VNJOBS_DB", str(tmp_path / "warehouse" / "x.duckdb"))


def test_build_command_runs_the_warehouse_build():
    assert cli.HANDLERS["build"] is build.run


def test_work_folders_exist_before_a_step_runs(monkeypatch):
    seen: list[bool] = []
    monkeypatch.setitem(
        cli.HANDLERS,
        "build",
        lambda: seen.append(config.WORK_DIR.is_dir() and config.warehouse_path().parent.is_dir()),
    )

    assert cli.main(["build"]) == 0
    assert seen == [True]


def fail_with(error: Exception):
    def handler() -> None:
        raise error

    return handler


def test_help_lists_every_command(capsys):
    assert cli.main(["--help"]) == 0

    output = capsys.readouterr().out
    assert all(command in output for command in COMMANDS)


@pytest.mark.parametrize("argv", [[], ["unknown"]])
def test_usage_errors_return_a_nonzero_code(argv, capsys):
    assert cli.main(argv) == 2
    assert "usage:" in capsys.readouterr().err


@pytest.mark.parametrize("command", cli.PIPELINE)
def test_command_runs_only_its_handler(command, calls):
    assert cli.main([command]) == 0
    assert calls == [command]


def test_all_runs_the_pipeline_in_order(calls):
    assert cli.main(["all"]) == 0
    assert calls == ["ingest", "build", "check", "train", "export"]


def test_all_stops_at_the_first_failing_step(calls, monkeypatch, capsys):
    monkeypatch.setitem(cli.HANDLERS, "check", fail_with(VnjobsError("counts\ndiffer")))

    assert cli.main(["all"]) == 1
    assert calls == ["ingest", "build"]
    assert capsys.readouterr().err == "vnjobs check: error: counts differ\n"


def test_missing_handler_is_reported_on_stderr(monkeypatch, capsys):
    monkeypatch.setitem(cli.HANDLERS, "train", None)

    assert cli.main(["train"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "vnjobs train: error: command 'train' is not implemented yet\n"


def test_unexpected_errors_are_not_swallowed(monkeypatch):
    monkeypatch.setitem(cli.HANDLERS, "build", fail_with(RuntimeError("bug")))

    with pytest.raises(RuntimeError, match="bug"):
        cli.main(["build"])


def test_vietnamese_error_text_does_not_crash_a_cp1252_stream(monkeypatch):
    buffer = io.BytesIO()
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(buffer, encoding="cp1252"))
    monkeypatch.setitem(cli.HANDLERS, "check", fail_with(VnjobsError("thiếu dữ liệu")))

    assert cli.main(["check"]) == 1
    sys.stderr.flush()
    assert b"vnjobs check: error:" in buffer.getvalue()
