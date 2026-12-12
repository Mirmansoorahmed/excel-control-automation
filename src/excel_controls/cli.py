"""CLI: control-check workbook.xlsx rules.yaml [--out ..] [--json ..]
     control-check se-auftraege export.csv [se-rules.yaml]
         [--as-of YYYY-MM-DD] [--excel auff.xlsx] [--json auff.json]
         [--qualitative documents.csv] [--previous findings.json]

Exit codes (CI-friendly):
- 0 — no findings, all controls passed
- 1 — findings exist, follow-up needed
- 2 — usage / input error (missing file, invalid YAML, invalid rule, ...)

The input workbook is opened read-only and is never modified.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .ai_triage import ai_triage_findings, get_provider
from .documents import (
    document_file_findings,
    load_document_manifest,
    scan_document_dir,
)
from .engine import run_checks
from .report import render_markdown, write_reports
from .rules import RuleError, load_rules
from .se_auftraege import (
    SEError,
    load_document_extracts,
    load_export,
    load_previous_findings,
    load_se_config,
    render_se_json,
    run_se_checks,
    triage_findings,
    verify_findings,
    write_auffaelligkeiten_excel,
)
from .workbook import WorkbookError, WorkbookView
from .workflow import (
    WorkflowError,
    evidence_pack,
    load_workflow_config,
    render_simulation,
    simulate_wave,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="control-check",
        description=(
            "Run declarative Excel control checks against a workbook "
            "(read-only) and report findings as Markdown/JSON. "
            "Subcommand 'se-auftraege' checks an SE-Auftrag export "
            "(CSV/Excel) for quantitative Auffaelligkeiten."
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


def build_se_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="control-check se-auftraege",
        description=(
            "Quantitative SE-Auftrag control: ingest a CSV/Excel export "
            "(read-only), flag orders open longer than the configured "
            "months and missing required documents, and write an "
            "Auffaelligkeiten Excel/JSON. With --previous, re-check "
            "previous findings against this fresh export instead of "
            "blind-closing them. Qualitative triage (--qualitative) "
            "only flags documents for human review; it never "
            "auto-passes content."
        ),
    )
    parser.add_argument(
        "export", help="SE-Auftrag export (.csv or .xlsx), read-only")
    parser.add_argument(
        "rules", nargs="?", default=None,
        help="SE rules YAML (default: built-in defaults, 3 months)")
    parser.add_argument(
        "--as-of", default=None, metavar="YYYY-MM-DD",
        help="Control date (default: today)")
    parser.add_argument(
        "--excel", default=None,
        help="Write Auffaelligkeiten workbook (.xlsx) to this file")
    parser.add_argument(
        "--json", default=None, dest="json_out",
        help="Write findings JSON to this file")
    parser.add_argument(
        "--qualitative", default=None, metavar="DOCUMENTS.csv",
        help="Document extracts CSV for flag-only qualitative triage")
    parser.add_argument(
        "--qualitative-files", default=None, metavar="MANIFEST.csv",
        help="Manifest CSV mapping real document files "
             "(.pdf/.docx/.xlsx/.txt/.md) to SE-Auftrag/document; "
             "files are opened and triage-flagged, never auto-passed")
    parser.add_argument(
        "--qualitative-dir", default=None, metavar="DIR",
        help="Folder with files named SE-12345__Architektur.pdf; "
             "opened and triage-flagged, never auto-passed")
    parser.add_argument(
        "--ai-triage", default=None, metavar="PROVIDER",
        help="AI pre-check provider for --qualitative extracts "
             "(only 'mock' ships here; flag-only, human decides, "
             "no network)")
    parser.add_argument(
        "--previous", default=None, metavar="FINDINGS.json",
        help="Previous findings JSON: verify against this fresh "
             "export (verified only if closed and documents complete)")
    return parser


def _main_se(argv: list[str]) -> int:
    args = build_se_parser().parse_args(argv)
    try:
        as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    except ValueError:
        print(f"control-check: error: --as-of must be YYYY-MM-DD, "
              f"got {args.as_of!r}", file=sys.stderr)
        return 2
    try:
        config = load_se_config(args.rules)
        orders = load_export(args.export, config)
        if args.previous:
            previous = load_previous_findings(args.previous)
            findings = verify_findings(previous, orders, config, as_of)
        else:
            findings = run_se_checks(orders, config, as_of)
            if args.qualitative:
                extracts = load_document_extracts(args.qualitative)
                findings = findings + triage_findings(
                    extracts, config, as_of)
                if args.ai_triage:
                    findings = findings + ai_triage_findings(
                        extracts, config, as_of,
                        get_provider(args.ai_triage))
            if args.qualitative_files:
                findings = findings + document_file_findings(
                    load_document_manifest(args.qualitative_files),
                    config, as_of)
            if args.qualitative_dir:
                findings = findings + document_file_findings(
                    scan_document_dir(args.qualitative_dir),
                    config, as_of)
    except (SEError, ValueError) as exc:
        print(f"control-check: error: {exc}", file=sys.stderr)
        return 2
    try:
        if args.excel:
            write_auffaelligkeiten_excel(findings, orders, config,
                                         args.excel)
            print(f"Wrote {args.excel}")
        if args.json_out:
            payload = render_se_json(
                findings, Path(args.export).name, config, as_of,
                len(orders))
            Path(args.json_out).write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8")
            print(f"Wrote {args.json_out}")
    except OSError as exc:
        print(f"control-check: error: cannot write report: {exc}",
              file=sys.stderr)
        return 2
    open_count = sum(1 for f in findings if f.status == "open")
    if not args.excel and not args.json_out:
        for finding in findings:
            print(f"{finding.id} [{finding.severity}] {finding.type} "
                  f"{finding.se_auftrag} {finding.bearbeiter}: "
                  f"{finding.actual} (status: {finding.status})")
    if open_count:
        print(f"control-check: FAIL — {open_count} open "
              f"Auffaelligkeit(en) in {Path(args.export).name} "
              f"({len(orders)} SE-Auftraege, as of {as_of})",
              file=sys.stderr)
        return 1
    print(f"control-check: PASS — no open Auffaelligkeiten in "
          f"{Path(args.export).name} ({len(orders)} SE-Auftraege, "
          f"as of {as_of})")
    return 0


def _main_workflow_demo(argv: list[str]) -> int:
    """Synthetic end-to-end loop simulation (docs/data-flow.md).

    Records drafts/approvals/sent/replies in memory only; sends
    nothing, connects to nothing.
    """
    parser = argparse.ArgumentParser(
        prog="control-check workflow-demo",
        description="Simulate the quantitative -> reminder -> "
                    "reply -> re-check -> qualitative -> human "
                    "decision loop on synthetic SE-Aufträge.")
    parser.add_argument("--orders", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261212)
    parser.add_argument("--rules", default=None,
                        help="se-rules.yaml for loop timers/rulebook")
    parser.add_argument("--json", default=None, dest="json_out",
                        help="Write waves + evidence packs JSON")
    args = parser.parse_args(argv)
    if args.orders <= 0:
        print("control-check: error: --orders must be positive",
              file=sys.stderr)
        return 2
    try:
        config = load_workflow_config(args.rules)
    except WorkflowError as exc:
        print(f"control-check: error: {exc}", file=sys.stderr)
        return 2
    result = simulate_wave(order_count=args.orders, seed=args.seed,
                           config=config)
    print(render_simulation(result))
    if args.json_out:
        payload = {
            "seed": result.seed,
            "order_count": result.order_count,
            "rulebook_version": config.rulebook_version,
            "waves": result.waves,
            "final_counts": result.final_counts(),
            "evidence_packs": [evidence_pack(c, config)
                               for c in result.cases],
            "note": "Synthetic simulation only. No email sent, "
                    "no system connected.",
        }
        try:
            Path(args.json_out).write_text(
                json.dumps(payload, indent=2, ensure_ascii=False)
                + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"control-check: error: cannot write report: {exc}",
                  file=sys.stderr)
            return 2
        print(f"Wrote {args.json_out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "se-auftraege":
        return _main_se(argv[1:])
    if argv and argv[0] == "workflow-demo":
        return _main_workflow_demo(argv[1:])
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
