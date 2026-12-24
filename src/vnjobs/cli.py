"""Command line entry point: ``vnjobs <command>``."""

import argparse
import sys
from collections.abc import Callable, Sequence

from vnjobs import VnjobsError, build, check, config, ingest

Handler = Callable[[], None]

PIPELINE: tuple[str, ...] = ("ingest", "build", "check", "train", "export")

HELP: dict[str, str] = {
    "ingest": "load the source datasets",
    "build": "run dbt staging, enrichment and dbt marts",
    "check": "compare the warehouse against the control numbers",
    "train": "train the salary model",
    "export": "write the published aggregates",
    "all": "run " + ", ".join(PIPELINE) + " in order",
}

# A command is implemented by replacing its ``None`` with a function that takes no
# arguments and raises ``VnjobsError`` on an expected failure.
HANDLERS: dict[str, Handler | None] = {name: None for name in PIPELINE}
HANDLERS["ingest"] = ingest.run
HANDLERS["build"] = build.run
HANDLERS["check"] = check.run


def _train() -> None:
    # Imported here so that the other commands do not wait for scikit-learn.
    from vnjobs.salary_model import train

    train.run()


HANDLERS["train"] = _train


def _export() -> None:
    from vnjobs import export

    export.run()


HANDLERS["export"] = _export


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vnjobs", description="Vietnam data and AI job market pipeline."
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    for name, text in HELP.items():
        commands.add_parser(name, help=text, description=text)
    return parser


def run_step(name: str) -> None:
    handler = HANDLERS[name]
    if handler is None:
        raise VnjobsError(f"command '{name}' is not implemented yet")
    config.ensure_work_dirs()
    handler()


def _escape_unencodable_output() -> None:
    # A redirected Windows stream uses cp1252, which cannot encode Vietnamese text.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return the process exit code."""
    _escape_unencodable_output()
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exit_request:  # raised by argparse for --help and usage errors
        return int(exit_request.code or 0)

    steps = PIPELINE if args.command == "all" else (args.command,)
    for step in steps:
        try:
            run_step(step)
        except VnjobsError as error:
            message = " ".join(str(error).split())
            print(f"vnjobs {step}: error: {message}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
