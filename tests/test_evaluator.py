"""Tests for the minimal formula evaluator."""

import pytest

from excel_controls.evaluator import (
    UnknownFormula,
    evaluate_formula,
    is_error_value,
)


def _eval(formula, values):
    def resolve(ref):
        return values.get(ref)

    def resolve_range(start, end):
        from excel_controls.workbook import range_addresses

        return [values.get(addr) for addr in range_addresses(f"{start}:{end}")]

    return evaluate_formula(formula, resolve, resolve_range)


def test_arithmetic():
    assert _eval("=1+2*3", {}) == 7
    assert _eval("=(1+2)*3", {}) == 9
    assert _eval("=-5+3", {}) == -2


def test_cell_refs():
    assert _eval("=B4+C4", {"B4": 10, "C4": 5}) == 15
    assert _eval("=B4/B$10", {"B4": 100, "B10": 4}) == 25


def test_empty_ref_is_zero():
    assert _eval("=B4+1", {}) == 1  # empty cell counts as 0, like Excel


def test_sum_range():
    assert _eval("=SUM(B4:B6)", {"B4": 1, "B5": 2, "B6": 3}) == 6
    assert _eval("=SUM(B4:B6)", {"B4": 1, "B5": None, "B6": 3}) == 4


def test_average_and_count():
    assert _eval("=AVERAGE(B4:B6)", {"B4": 1, "B5": 2, "B6": 3}) == 2
    assert _eval("=COUNT(B4:B6)", {"B4": 1, "B5": "text", "B6": 3}) == 2


def test_division_by_zero_is_error_string():
    result = _eval("=B4/C4", {"B4": 10, "C4": 0})
    assert result == "#DIV/0!"
    assert is_error_value(result)


def test_error_propagates():
    assert _eval("=B4+1", {"B4": "#REF!"}) == "#REF!"
    assert _eval("=SUM(B4:B5)", {"B4": 1, "B5": "#VALUE!"}) == "#VALUE!"


def test_unknown_function_raises():
    with pytest.raises(UnknownFormula):
        _eval("=VLOOKUP(1, B4:B6, 1)", {"B4": 1})


def test_is_error_value():
    assert is_error_value("#DIV/0!")
    assert is_error_value("#REF!")
    assert not is_error_value(0)
    assert not is_error_value("M. Berger")
    assert not is_error_value(None)
