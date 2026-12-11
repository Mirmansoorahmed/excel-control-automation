"""Minimal, safe formula evaluation.

Excel formulas are treated as DATA, never executed. This module only
evaluates a small, well-defined subset that control checks need:

- cell references (``B4``, ``B$10`` — ``$`` is ignored)
- ranges inside ``SUM`` / ``AVERAGE`` / ``COUNT`` (``SUM(B4:B9)``)
- arithmetic: ``+`` ``-`` ``*`` ``/`` and parentheses, unary minus
- numeric literals

Anything else (``IF``, ``VLOOKUP``, string functions, ...) raises
:class:`UnknownFormula` and the caller falls back to the cached value
Excel stored in the file. Division by zero returns the Excel error
string ``#DIV/0!`` instead of raising, so the ``no_error`` rule can
flag it. Macros are never involved: openpyxl does not execute them,
and this evaluator never sees them.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

ERROR_STRINGS = frozenset(
    {"#DIV/0!", "#REF!", "#VALUE!", "#NAME?", "#N/A", "#NULL!", "#NUM!"}
)

_FUNCTIONS = {"SUM", "AVERAGE", "COUNT"}

_TOKEN_RE = re.compile(
    r"""
    \s*(?:
        (?P<number>\d+(?:\.\d+)?)
      | (?P<ident>[A-Za-z_][A-Za-z0-9_.]*)
      | (?P<op>[+\-*/(),:])
    )
    """,
    re.VERBOSE,
)

_CELL_RE = re.compile(r"^[A-Za-z]{1,3}\$?\d+$")


class UnknownFormula(ValueError):
    """Raised when a formula uses constructs this evaluator cannot handle."""


class FormulaError(ValueError):
    """Raised when a formula cannot be parsed at all."""


def is_error_value(value: Any) -> bool:
    """True if *value* is an Excel error string such as ``#DIV/0!``."""
    return isinstance(value, str) and value.strip().upper() in ERROR_STRINGS


def _tokenize(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        match = _TOKEN_RE.match(text, pos)
        if not match or match.end() == pos:
            raise FormulaError(f"Cannot tokenize formula at: {text[pos:]!r}")
        pos = match.end()
        kind = match.lastgroup or "op"
        tokens.append((kind, match.group().strip()))
    tokens.append(("end", ""))
    return tokens


class _Parser:
    """Recursive-descent parser for the supported formula subset."""

    def __init__(self, tokens: list[tuple[str, str]], resolve: Callable[[str], Any]):
        self.tokens = tokens
        self.pos = 0
        self.resolve = resolve

    def peek(self) -> tuple[str, str]:
        return self.tokens[self.pos]

    def next(self) -> tuple[str, str]:
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def expect(self, value: str) -> None:
        kind, text = self.next()
        if text != value:
            raise FormulaError(f"Expected {value!r}, got {text!r}")

    def parse(self) -> Any:
        result = self.parse_expr()
        if self.peek()[0] != "end":
            raise FormulaError("Unexpected trailing tokens in formula")
        return result

    def parse_expr(self) -> Any:
        result = self.parse_term()
        while self.peek()[1] in ("+", "-"):
            op = self.next()[1]
            right = self.parse_term()
            result = self._apply(op, result, right)
        return result

    def parse_term(self) -> Any:
        result = self.parse_factor()
        while self.peek()[1] in ("*", "/"):
            op = self.next()[1]
            right = self.parse_factor()
            result = self._apply(op, result, right)
        return result

    def parse_factor(self) -> Any:
        kind, text = self.next()
        if kind == "number":
            return float(text) if "." in text else int(text)
        if kind == "op" and text == "-":
            value = self.parse_factor()
            if is_error_value(value):
                return value
            if isinstance(value, (int, float)):
                return -value
            raise UnknownFormula("Unary minus on non-numeric value")
        if kind == "op" and text == "(":
            result = self.parse_expr()
            self.expect(")")
            return result
        if kind == "ident":
            return self._ident(text)
        raise FormulaError(f"Unexpected token {text!r}")

    def _ident(self, text: str) -> Any:
        upper = text.upper()
        if upper in _FUNCTIONS and self.peek()[1] == "(":
            self.next()  # consume "("
            return self._function(upper)
        if _CELL_RE.match(text):
            ref = text.replace("$", "").upper()
            value = self.resolve(ref)
            if value is None:
                return 0  # Excel treats an empty referenced cell as 0
            return value
        raise UnknownFormula(f"Unsupported identifier: {text!r}")

    def _function(self, name: str) -> Any:
        # Only single-range arguments are supported: SUM(B4:B9).
        start_kind, start = self.next()
        if start_kind != "ident" or not _CELL_RE.match(start):
            raise UnknownFormula(f"{name} needs a cell range, got {start!r}")
        self.expect(":")
        end_kind, end = self.next()
        if end_kind != "ident" or not _CELL_RE.match(end):
            raise UnknownFormula(f"{name} needs a cell range, got {end!r}")
        self.expect(")")
        start_ref = start.replace("$", "").upper()
        end_ref = end.replace("$", "").upper()
        values = self.resolve_range(start_ref, end_ref)
        if name == "SUM":
            return self._sum(values)
        if name == "AVERAGE":
            numbers = [v for v in values if isinstance(v, (int, float))]
            if not numbers:
                return "#DIV/0!"
            return sum(numbers) / len(numbers)
        if name == "COUNT":
            return len([v for v in values if isinstance(v, (int, float))])
        raise UnknownFormula(f"Unsupported function: {name}")

    def resolve_range(self, start_ref: str, end_ref: str) -> list[Any]:
        raise NotImplementedError("resolve_range is wired up by evaluate_formula")

    @staticmethod
    def _sum(values: list[Any]) -> Any:
        total: int | float = 0
        for value in values:
            if value is None:
                continue
            if is_error_value(value):
                return value
            if isinstance(value, (int, float)):
                total += value
        return total

    @staticmethod
    def _apply(op: str, left: Any, right: Any) -> Any:
        if is_error_value(left):
            return left
        if is_error_value(right):
            return right
        if not isinstance(left, (int, float)) or not isinstance(right, (int, float)):
            raise UnknownFormula(f"Operator {op!r} on non-numeric values")
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            if right == 0:
                return "#DIV/0!"
            return left / right
        raise FormulaError(f"Unknown operator {op!r}")


def evaluate_formula(
    formula: str,
    resolve: Callable[[str], Any],
    resolve_range: Callable[[str, str], list[Any]],
) -> Any:
    """Evaluate *formula* (with or without a leading ``=``).

    ``resolve`` maps a normalised cell reference (``"B4"``) to its value,
    ``resolve_range`` maps a start/end reference pair to the cell values
    in that range. Raises :class:`UnknownFormula` for unsupported
    constructs and :class:`FormulaError` for unparseable input.
    """
    text = formula.strip()
    if text.startswith("="):
        text = text[1:]
    text = text.replace("$", "")  # absolute refs (B$10) behave like B10 here
    tokens = _tokenize(text)
    parser = _Parser(tokens, resolve)
    parser.resolve_range = resolve_range  # type: ignore[method-assign]
    return parser.parse()
