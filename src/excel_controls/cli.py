"""CLI: control-check workbook.xlsx rules.yaml
    [--out findings.md] [--json findings.json]

Exit codes (CI-friendly):
- 0 — no findings, all controls passed
- 1 — findings exist, follow-up needed
- 2 — usage / input error (missing file, invalid YAML, invalid rule, ...)

The input workbook is opened read-only and is never modified.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .engine import run_checks
from .report import render_markdown, write_reports
from .rules import RuleError, load_rules
from .workbook import WorkbookError, WorkbookView


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="control-check",
        description=(
            "Run declarative Excel control checks against a workbook "
            "(read-only) and report findings as Markdown/JSON."
        ),
    )
    parser.add_argument("workbook", help="Path to the .xlsx workbook to check")
    parser.add_argument("rules", help="Path to the YAML file with control rules")
    parser.add_argument(
        "--out", default=None,
        help="Write the Markdown report to this file (default: print to stdout)",
    )
    parser.add_argument(
        "--json", default=None, dest="json_out",
        help="Write the JSON report to this file",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        rules = load_rules(args.rules)
        with WorkbookView(args.workbook) as view:
            findings = run_checks(view, rules)
    except (RuleError, WorkbookError) as exc:
        print(f"control-check: error: {exc}", file=sys.stderr)
        return 2

    workbook_name = Path(args.workbook).name
    if args.out is None and args.json_out is None:
        print(render_markdown(findings, workbook_name, args.rules, len(rules)))
    else:
        try:
            write_reports(
                findings, workbook_name, args.rules, len(rules),
                args.out, args.json_out,
            )
        except OSError as exc:
            print(f"control-check: error: cannot write report: {exc}", file=sys.stderr)
            return 2
        for target in (args.out, args.json_out):
            if target:
                print(f"Wrote {target}")

    if findings:
        print(
            f"control-check: FAIL — {len(findings)} finding(s) in {workbook_name}",
            file=sys.stderr,
        )
        return 1
    print(f"control-check: PASS — no findings in {workbook_name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
