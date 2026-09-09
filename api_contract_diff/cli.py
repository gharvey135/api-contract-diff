"""Command line entry point.

Exit codes:
  0  no change at or above the ``--fail-on`` threshold
  1  at least one change at or above the threshold
  2  a spec could not be loaded or the arguments were invalid
"""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from api_contract_diff import __version__
from api_contract_diff.differ import diff_specs
from api_contract_diff.loader import LoaderError, load_spec
from api_contract_diff.report import FORMATS, render
from api_contract_diff.rules import Severity

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="api-contract-diff",
        description="Diff two OpenAPI 3.x specs and classify every change as BREAKING, WARNING, or INFO.",
    )
    parser.add_argument("old", help="baseline spec (JSON or YAML)")
    parser.add_argument("new", help="candidate spec (JSON or YAML)")
    parser.add_argument("--format", choices=FORMATS, default="text", help="output format (default: text)")
    parser.add_argument(
        "--fail-on",
        choices=("breaking", "warning", "none"),
        default="breaking",
        help="lowest severity that makes the command exit 1 (default: breaking)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        old_spec = load_spec(args.old)
        new_spec = load_spec(args.new)
    except LoaderError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    changes = diff_specs(old_spec, new_spec)
    sys.stdout.write(render(changes, args.format, args.old, args.new))

    if args.fail_on == "none":
        return EXIT_OK
    threshold = Severity.BREAKING if args.fail_on == "breaking" else Severity.WARNING
    return EXIT_FAIL if any(c.severity >= threshold for c in changes) else EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
