"""Tests for the check engine, incl. the demo workbooks end to end."""

from pathlib import Path

from generate_demo import build_workbook  # noqa: E402  (demo/ on sys.path)
from openpyxl import Workbook

from excel_controls.engine import run_checks
from excel_controls.rules import Rule, load_rules
from excel_controls.workbook import WorkbookView

ROOT = Path(__file__).resolve().parent.parent


def _rule(rule_id, rule_type, **params):
    return Rule(
        id=rule_id, type=rule_type, description="", description_de="",
        severity="high", params={"sheet": "S", **params},
    )


def _workbook(tmp_path, cells, name="t.xlsx"):
    wb = Workbook()
    ws = wb.active
    ws.title = "S"
    for addr, value in cells.items():
        ws[addr] = value
    path = tmp_path / name
    wb.save(path)
    return path


def _findings(path, rules):
    with WorkbookView(path) as view:
        return run_checks(view, rules)


# --- totals_tie ---------------------------------------------------------

def test_totals_tie_pass(tmp_path):
    path = _workbook(tmp_path, {"B4": 10, "B5": 20, "B10": "=SUM(B4:B5)"})
    assert _findings(path, [_rule("t", "totals_tie",
                                  total_cell="B10", sum_range="B4:B5")]) == []


def test_totals_tie_fail(tmp_path):
    path = _workbook(tmp_path, {"B4": 10, "B5": 20, "B10": 25})
    findings = _findings(path, [_rule("t", "totals_tie",
                                      total_cell="B10", sum_range="B4:B5")])
    assert len(findings) == 1
    assert findings[0].expected == 30
    assert findings[0].actual == 25
    assert findings[0].cell == "B10"


def test_totals_tie_tolerance(tmp_path):
    path = _workbook(tmp_path, {"B4": 10.005, "B5": 20, "B10": 30.01})
    findings = _findings(path, [_rule("t", "totals_tie", total_cell="B10",
                                      sum_range="B4:B5", tolerance=0.01)])
    assert findings == []  # 0.005 difference is within tolerance


# --- no_error -----------------------------------------------------------

def test_no_error_div_zero(tmp_path):
    path = _workbook(tmp_path, {"D4": "=B4/C4", "B4": 10, "C4": 0})
    findings = _findings(path, [_rule("e", "no_error", range="D4:D4")])
    assert len(findings) == 1
    assert findings[0].actual == "#DIV/0!"


def test_no_error_literal_error_string(tmp_path):
    path = _workbook(tmp_path, {"D4": "#REF!"})
    findings = _findings(path, [_rule("e", "no_error", range="D4:D4")])
    assert len(findings) == 1


def test_no_error_pass(tmp_path):
    path = _workbook(tmp_path, {"D4": "=B4/C4", "B4": 10, "C4": 2})
    assert _findings(path, [_rule("e", "no_error", range="D4:D4")]) == []


# --- range_bound ----------------------------------------------------------

def test_range_bound(tmp_path):
    rule = _rule("r", "range_bound", range="B4:B6", min=0, max=50000)
    path = _workbook(tmp_path, {"B4": -5, "B5": 0, "B6": 50000})
    findings = _findings(path, [rule])
    assert [f.cell for f in findings] == ["B4"]  # boundaries 0 / 50000 pass
    path = _workbook(tmp_path, {"B4": 50001}, name="t2.xlsx")
    assert len(_findings(path, [rule])) == 1


# --- approval_present -----------------------------------------------------

def test_approval_present(tmp_path):
    rule = _rule("a", "approval_present", range="E4:E6")
    path = _workbook(tmp_path, {"E4": "M. Berger", "E5": "", "E6": None})
    findings = _findings(path, [rule])
    assert [f.cell for f in findings] == ["E5", "E6"]


# --- no_hardcode ------------------------------------------------------------

def test_no_hardcode(tmp_path):
    rule = _rule("h", "no_hardcode", range="G4:G6")
    path = _workbook(
        tmp_path,
        {"G4": "=B4/B10", "G5": 0.12, "G6": None, "B4": 10, "B10": 100},
    )
    findings = _findings(path, [rule])
    assert [f.cell for f in findings] == ["G5"]  # formula + empty pass


# --- demo workbooks end to end ------------------------------------------

def _save_demo(tmp_path):
    clean = tmp_path / "clean.xlsx"
    broken = tmp_path / "broken.xlsx"
    build_workbook(broken=False).save(clean)
    build_workbook(broken=True).save(broken)
    return clean, broken


def test_demo_clean_has_zero_findings(tmp_path):
    clean, _ = _save_demo(tmp_path)
    assert _findings(clean, load_rules(ROOT / "rules.yaml")) == []


def test_demo_broken_has_five_findings_one_per_rule(tmp_path):
    _, broken = _save_demo(tmp_path)
    findings = _findings(broken, load_rules(ROOT / "rules.yaml"))
    assert len(findings) == 5
    assert sorted(f.rule_id for f in findings) == sorted(
        r.id for r in load_rules(ROOT / "rules.yaml")
    )
    by_rule = {f.rule_id: f for f in findings}
    assert by_rule["total-ties"].cell == "B10"
    assert by_rule["no-formula-errors"].cell == "D6"
    assert by_rule["amount-in-range"].cell == "B8"
    assert by_rule["approval-present"].cell == "E5"
    assert by_rule["share-is-formula"].cell == "G8"


def test_demo_decoys_are_not_flagged(tmp_path):
    _, broken = _save_demo(tmp_path)
    findings = _findings(broken, load_rules(ROOT / "rules.yaml"))
    flagged = {f.cell for f in findings}
    # B5 = 0.00 is a genuine zero amount (in range); F7 is an empty
    # optional comment cell. Neither may ever be flagged.
    assert "B5" not in flagged
    assert "F7" not in flagged


# --- completeness --------------------------------------------------------

def test_completeness_pass(tmp_path):
    path = _workbook(tmp_path, {"A4": "DE001", "A5": "DE002", "A6": "DE003"})
    assert _findings(path, [_rule("c", "completeness",
                                  range="A4:A6")]) == []


def test_completeness_fail(tmp_path):
    path = _workbook(tmp_path, {"A4": "DE001", "A6": "DE003"})
    findings = _findings(path, [_rule("c", "completeness", range="A4:A6")])
    assert len(findings) == 1
    assert findings[0].cell == "A5"
    assert findings[0].expected == "a value"
    assert findings[0].actual is None


def test_formula_cycle_does_not_hang(tmp_path):
    from openpyxl import Workbook

    from excel_controls.workbook import WorkbookView
    path = tmp_path / "cycle.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "S"
    sheet["A1"] = "=B1"
    sheet["B1"] = "=A1"
    workbook.save(path)
    with WorkbookView(path) as view:
        assert view.cell("S", "A1").value == "#VALUE!"
