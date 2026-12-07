"""Command line entry point for the human evaluation (the human-eval script)."""

from __future__ import annotations

import argparse
import importlib
import sys
from types import ModuleType

from getwork.evaluation.args import EXIT_USAGE
from getwork.evaluation.humaneval import store

COMMAND_MODULES: tuple[str, ...] = ("cmd_select", "cmd_label", "cmd_report")
USAGE_ERRORS: tuple[type[BaseException], ...] = (
    ValueError, FileNotFoundError, KeyError, store.LockError,
)


def _command_modules() -> dict[str, ModuleType]:
    by_command: dict[str, ModuleType] = {}
    for name in COMMAND_MODULES:
        module = importlib.import_module(f"getwork.evaluation.humaneval.{name}")
        by_command.update({command: module for command in module.COMMANDS})
    return by_command


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="human-eval", description="Human labels for the evaluation: select, label, report."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for module in dict.fromkeys(_command_modules().values()):
        module.add_parser(sub)
    return parser


def _error(exc: BaseException) -> int:
    message = str(exc.args[0]) if isinstance(exc, KeyError) and exc.args else str(exc)
    print(f"error: {message}", file=sys.stderr)
    return EXIT_USAGE


def main(argv: list[str] | None = None) -> int:
    """Exit codes: 0 ok, 2 usage or input error."""
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exit_:
        return exit_.code if isinstance(exit_.code, int) else EXIT_USAGE
    try:
        return _command_modules()[args.command].run(args)
    except USAGE_ERRORS as exc:
        return _error(exc)


if __name__ == "__main__":
    raise SystemExit(main())
