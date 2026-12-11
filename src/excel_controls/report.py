"""Reporters: findings as human-readable Markdown and machine-readable JSON."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .engine import Finding

_SEVERITY_EMOJI = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵"}


def _summary(findings: list[Finding]) -> dict[str, int]:
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for finding in findings:
        counts[finding.severity] += 1
    return counts


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def render_markdown(
    findings: list[Finding],
    workbook_name: str,
    rules_path: str,
    rule_count: int,
) -> str:
    counts = _summary(findings)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# Excel Control Check — {workbook_name}",
        "",
        f"Checked {workbook_name} against {rule_count} control rule(s) "
        f"from `{rules_path}` on {now}.",
        "",
        "## Summary",
        "",
        f"- **Findings: {len(findings)}** "
        f"(critical: {counts['critical']}, high: {counts['high']}, "
        f"medium: {counts['medium']}, low: {counts['low']})",
        "- Result: **"
        + ("FAIL — findings need follow-up" if findings
           else "PASS — no findings")
        + "**",
        "",
    ]
    if not findings:
        lines += [
            "No findings. All control rules passed for this workbook.",
            "",
        ]
        return "\n".join(lines)
    lines += ["## Findings", ""]
    for finding in findings:
        badge = _SEVERITY_EMOJI[finding.severity]
        lines += [
            f"### {badge} {finding.severity.upper()} — {finding.rule_id} "
            f"(`{finding.sheet}!{finding.cell}`)",
            "",
            f"- **Rule:** {finding.rule_id} ({finding.rule_type})",
            f"- **Finding:** {finding.message}",
            f"- **Befund (DE):** {finding.message_de}",
            f"- **Expected:** {_fmt(finding.expected)}",
            f"- **Actual:** {_fmt(finding.actual)}",
            "",
        ]
    return "\n".join(lines)


def render_json(
    findings: list[Finding],
    workbook_name: str,
    rules_path: str,
    rule_count: int,
) -> dict[str, Any]:
    counts = _summary(findings)
    return {
        "tool": "excel_controls",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "workbook": workbook_name,
        "rules_file": rules_path,
        "rule_count": rule_count,
        "finding_count": len(findings),
        "counts_by_severity": counts,
        "result": "FAIL" if findings else "PASS",
        "findings": [finding.to_dict() for finding in findings],
    }


def write_reports(
    findings: list[Finding],
    workbook_name: str,
    rules_path: str,
    rule_count: int,
    md_path: str | Path | None,
    json_path: str | Path | None,
) -> None:
    if md_path is not None:
        Path(md_path).write_text(
            render_markdown(findings, workbook_name, rules_path, rule_count),
            encoding="utf-8",
        )
    if json_path is not None:
        Path(json_path).write_text(
            json.dumps(
                render_json(findings, workbook_name, rules_path, rule_count),
                indent=2, ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
