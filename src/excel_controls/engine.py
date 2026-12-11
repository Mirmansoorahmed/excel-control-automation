"""Check engine: runs rules against a workbook and returns findings.

One finding per violated cell (or per violated total). Each finding
carries the rule id, severity, cell address, a message in English and
German, and the expected vs. actual values — everything a human needs
to follow up on the anomaly without re-running the tool.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .evaluator import is_error_value
from .rules import Rule
from .workbook import WorkbookView

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@dataclass(frozen=True)
class Finding:
    rule_id: str
    rule_type: str
    severity: str
    sheet: str
    cell: str
    message: str
    message_de: str
    expected: Any = None
    actual: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "rule_type": self.rule_type,
            "severity": self.severity,
            "sheet": self.sheet,
            "cell": self.cell,
            "message": self.message,
            "message_de": self.message_de,
            "expected": self.expected,
            "actual": self.actual,
        }


def _check_totals_tie(view: WorkbookView, rule: Rule) -> list[Finding]:
    sheet = rule.params["sheet"]
    total = view.cell(sheet, rule.params["total_cell"])
    values = [
        cell.value
        for cell in view.iter_range(sheet, rule.params["sum_range"])
        if isinstance(cell.value, (int, float))
    ]
    expected_sum = sum(values)
    tolerance = rule.params.get("tolerance", 0.01)
    if total.value is None:
        return [
            Finding(
                rule.id, rule.type, rule.severity, sheet,
                rule.params["total_cell"],
                f"Total cell {rule.params['total_cell']} is empty — "
                f"expected the sum of {rule.params['sum_range']} ({expected_sum}).",
                f"Die Summenzelle {rule.params['total_cell']} ist leer — "
                f"erwartet wurde die Summe von "
                f"{rule.params['sum_range']} ({expected_sum}).",
                expected=expected_sum, actual=None,
            )
        ]
    if is_error_value(total.value) or not isinstance(total.value, (int, float)):
        return [
            Finding(
                rule.id, rule.type, rule.severity, sheet,
                rule.params["total_cell"],
                f"Total cell {rule.params['total_cell']} has no numeric value "
                f"({total.value!r}) — cannot verify against the sum of "
                f"{rule.params['sum_range']}.",
                f"Die Summenzelle {rule.params['total_cell']} hat keinen "
                f"Zahlenwert ({total.value!r}) — Abgleich mit der Summe von "
                f"{rule.params['sum_range']} nicht möglich.",
                expected=expected_sum, actual=total.value,
            )
        ]
    if abs(total.value - expected_sum) > tolerance:
        return [
            Finding(
                rule.id, rule.type, rule.severity, sheet,
                rule.params["total_cell"],
                f"Total {total.value} does not equal the sum of "
                f"{rule.params['sum_range']} ({expected_sum}); "
                f"difference {round(total.value - expected_sum, 2)}.",
                f"Die Summe {total.value} stimmt nicht mit der Summe von "
                f"{rule.params['sum_range']} überein ({expected_sum}); "
                f"Differenz {round(total.value - expected_sum, 2)}.",
                expected=expected_sum, actual=total.value,
            )
        ]
    return []


def _check_no_error(view: WorkbookView, rule: Rule) -> list[Finding]:
    findings: list[Finding] = []
    for cell in view.iter_range(rule.params["sheet"], rule.params["range"]):
        if cell.is_error:
            findings.append(
                Finding(
                    rule.id, rule.type, rule.severity, rule.params["sheet"],
                    cell.address,
                    f"Cell {cell.address} contains the Excel error {cell.value!r}.",
                    f"Die Zelle {cell.address} enthält den "
                    f"Excel-Fehler {cell.value!r}.",
                    expected="a valid value", actual=cell.value,
                )
            )
    return findings


def _check_range_bound(view: WorkbookView, rule: Rule) -> list[Finding]:
    findings: list[Finding] = []
    low = rule.params.get("min")
    high = rule.params.get("max")
    for cell in view.iter_range(rule.params["sheet"], rule.params["range"]):
        if not isinstance(cell.value, (int, float)) or isinstance(cell.value, bool):
            continue  # empty / text cells are not this rule's job
        if (low is not None and cell.value < low) or (
            high is not None and cell.value > high
        ):
            findings.append(
                Finding(
                    rule.id, rule.type, rule.severity, rule.params["sheet"],
                    cell.address,
                    f"Value {cell.value} in {cell.address} is outside the "
                    f"allowed range [{low}, {high}].",
                    f"Der Wert {cell.value} in {cell.address} liegt außerhalb "
                    f"des zulässigen Bereichs [{low}, {high}].",
                    expected=f"[{low}, {high}]", actual=cell.value,
                )
            )
    return findings


def _check_approval_present(view: WorkbookView, rule: Rule) -> list[Finding]:
    findings: list[Finding] = []
    for cell in view.iter_range(rule.params["sheet"], rule.params["range"]):
        if cell.is_empty:
            findings.append(
                Finding(
                    rule.id, rule.type, rule.severity, rule.params["sheet"],
                    cell.address,
                    f"Approval (Freigabe) missing in {cell.address} — "
                    f"four-eyes principle not documented.",
                    f"Freigabe fehlt in {cell.address} — "
                    f"Vier-Augen-Prinzip nicht dokumentiert.",
                    expected="a name (approver)", actual=None,
                )
            )
    return findings


def _check_no_hardcode(view: WorkbookView, rule: Rule) -> list[Finding]:
    findings: list[Finding] = []
    for cell in view.iter_range(rule.params["sheet"], rule.params["range"]):
        if cell.is_empty:
            continue
        if cell.formula is None and isinstance(cell.value, (int, float)):
            findings.append(
                Finding(
                    rule.id, rule.type, rule.severity, rule.params["sheet"],
                    cell.address,
                    f"Cell {cell.address} holds a pasted value ({cell.value}) "
                    f"where a formula is expected — the check can silently "
                    f"become stale.",
                    f"Die Zelle {cell.address} enthält einen eingetippten Wert "
                    f"({cell.value}), wo eine Formel erwartet wird — die Prüfung "
                    f"kann unbemerkt veralten.",
                    expected="a formula", actual=cell.value,
                )
            )
    return findings


def _check_completeness(view: WorkbookView, rule: Rule) -> list[Finding]:
    findings: list[Finding] = []
    for cell in view.iter_range(rule.params["sheet"], rule.params["range"]):
        if cell.is_empty:
            findings.append(
                Finding(
                    rule.id, rule.type, rule.severity, rule.params["sheet"],
                    cell.address,
                    f"Required value missing in {cell.address} — "
                    f"completeness check failed.",
                    f"Pflichtwert fehlt in {cell.address} — "
                    f"Vollständigkeitsprüfung fehlgeschlagen.",
                    expected="a value", actual=None,
                )
            )
    return findings


_CHECKERS = {
    "totals_tie": _check_totals_tie,
    "no_error": _check_no_error,
    "range_bound": _check_range_bound,
    "approval_present": _check_approval_present,
    "no_hardcode": _check_no_hardcode,
    "completeness": _check_completeness,
}


def run_checks(view: WorkbookView, rules: list[Rule]) -> list[Finding]:
    """Run every rule; findings are sorted by severity, then rule, cell."""
    findings: list[Finding] = []
    for rule in rules:
        findings.extend(_CHECKERS[rule.type](view, rule))
    findings.sort(
        key=lambda f: (SEVERITY_ORDER[f.severity], f.rule_id, f.cell)
    )
    return findings
