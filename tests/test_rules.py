"""Tests for rule loading and validation."""

from pathlib import Path

import pytest

from excel_controls.rules import Rule, RuleError, load_rules

ROOT = Path(__file__).resolve().parent.parent


def test_load_demo_rules():
    rules = load_rules(ROOT / "rules.yaml")
    assert len(rules) == 5
    assert {r.id for r in rules} == {
        "total-ties",
        "no-formula-errors",
        "amount-in-range",
        "approval-present",
        "share-is-formula",
    }
    assert {r.type for r in rules} == {
        "totals_tie",
        "no_error",
        "range_bound",
        "approval_present",
        "no_hardcode",
    }


def test_malformed_yaml(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("rules: [unclosed", encoding="utf-8")
    with pytest.raises(RuleError, match="not valid YAML"):
        load_rules(bad)


def test_missing_file():
    with pytest.raises(RuleError, match="not found"):
        load_rules("/nonexistent/rules.yaml")


def test_missing_rules_key(tmp_path):
    path = tmp_path / "r.yaml"
    path.write_text("version: 1\n", encoding="utf-8")
    with pytest.raises(RuleError, match="missing top-level 'rules:'"):
        load_rules(path)


def test_unknown_type():
    with pytest.raises(RuleError, match="unknown type"):
        Rule(id="x", type="magic", description="", description_de="",
             severity="high", params={"sheet": "S", "range": "A1:A2"})


def test_duplicate_id(tmp_path):
    path = tmp_path / "r.yaml"
    path.write_text(
        "rules:\n"
        "  - {id: dup, type: no_error, severity: high, sheet: S, range: 'A1:A2'}\n"
        "  - {id: dup, type: no_error, severity: high, sheet: S, range: 'A1:A2'}\n",
        encoding="utf-8",
    )
    with pytest.raises(RuleError, match="Duplicate rule id"):
        load_rules(path)


def test_missing_param():
    with pytest.raises(RuleError, match="missing parameter"):
        Rule(id="x", type="totals_tie", description="", description_de="",
             severity="high", params={"sheet": "S", "total_cell": "B10"})


def test_bad_severity():
    with pytest.raises(RuleError, match="severity"):
        Rule(id="x", type="no_error", description="", description_de="",
             severity="urgent", params={"sheet": "S", "range": "A1:A2"})


def test_range_bound_needs_a_bound():
    with pytest.raises(RuleError, match="at least one of 'min' or 'max'"):
        Rule(id="x", type="range_bound", description="", description_de="",
             severity="high", params={"sheet": "S", "range": "A1:A2"})
