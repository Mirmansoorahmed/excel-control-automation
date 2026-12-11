"""Read-only workbook access.

The workbook is opened with openpyxl in read-only mode, twice: once for
formulas (``data_only=False``) and once for the values Excel cached when
it last saved the file (``data_only=True``). Nothing is ever written
back — the file on disk cannot change through this tool. The tests
verify that with a SHA-256 hash before and after a run.

Formula cells are resolved with the minimal evaluator in
:mod:`excel_controls.evaluator`; if a formula is outside that subset,
the cached value is used instead.
"""

from __future__ import annotations

import re
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .evaluator import FormulaError, UnknownFormula, evaluate_formula, is_error_value

_ADDR_RE = re.compile(r"^([A-Za-z]{1,3})\$?(\d+)$")


class WorkbookError(ValueError):
    """Raised for unreadable workbooks, missing sheets, bad addresses."""


@dataclass(frozen=True)
class CellInfo:
    """What one cell contains, after formula resolution."""

    address: str
    formula: str | None  # e.g. "=SUM(B4:B9)" or None for literal cells
    cached: Any  # value Excel stored at save time (None for openpyxl files)
    value: Any  # evaluated formula, cached value, or the literal itself

    @property
    def is_empty(self) -> bool:
        return self.value is None or (
            isinstance(self.value, str) and self.value.strip() == ""
        )

    @property
    def is_error(self) -> bool:
        return is_error_value(self.value)


def col_to_num(letters: str) -> int:
    result = 0
    for char in letters.upper():
        result = result * 26 + (ord(char) - ord("A") + 1)
    return result


def num_to_col(number: int) -> str:
    letters = ""
    while number > 0:
        number, remainder = divmod(number - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def parse_address(address: str) -> tuple[int, int]:
    """``"B10"`` -> ``(column_number, row_number)``; ``$`` is ignored."""
    match = _ADDR_RE.match(address.strip())
    if not match:
        raise WorkbookError(f"Invalid cell address: {address!r}")
    return col_to_num(match.group(1)), int(match.group(2))


def parse_range(range_text: str) -> tuple[tuple[int, int], tuple[int, int]]:
    """``"B4:B9"`` -> ``((2, 4), (2, 9))``. A single address is allowed."""
    parts = range_text.strip().split(":")
    if len(parts) == 1:
        start = end = parse_address(parts[0])
    elif len(parts) == 2:
        start, end = parse_address(parts[0]), parse_address(parts[1])
    else:
        raise WorkbookError(f"Invalid range: {range_text!r}")
    if start[0] > end[0] or start[1] > end[1]:
        raise WorkbookError(f"Range start is after range end: {range_text!r}")
    return start, end


MAX_RANGE_CELLS = 100_000
MAX_WORKBOOK_BYTES = 50 * 1024 * 1024


def range_addresses(range_text: str) -> list[str]:
    """All addresses in a range, row-major (``"B4:B5"`` -> ``["B4", "B5"]``)."""
    (col0, row0), (col1, row1) = parse_range(range_text)
    if (col1 - col0 + 1) * (row1 - row0 + 1) > MAX_RANGE_CELLS:
        raise WorkbookError(
            f"Range {range_text!r} exceeds {MAX_RANGE_CELLS} cells; "
            "refusing to materialise it")
    return [
        f"{num_to_col(col)}{row}"
        for row in range(row0, row1 + 1)
        for col in range(col0, col1 + 1)
    ]


class WorkbookView:
    """Read-only view of one .xlsx workbook."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_file():
            raise WorkbookError(f"Workbook not found: {self.path}")
        if self.path.stat().st_size > MAX_WORKBOOK_BYTES:
            raise WorkbookError(f"Workbook too large: {self.path}")
        try:
            with zipfile.ZipFile(self.path) as archive:
                infos = archive.infolist()
                if len(infos) > 2000 or sum(
                        i.file_size for i in infos) > 200 * 1024 * 1024:
                    raise WorkbookError(
                        "Workbook zip too large (possible zip bomb)")
        except zipfile.BadZipFile as exc:
            raise WorkbookError(f"Corrupt workbook {self.path}") from exc
        if self.path.suffix.lower() not in {".xlsx", ".xlsm"}:
            raise WorkbookError(
                f"Unsupported file type {self.path.suffix!r} — expected .xlsx"
            )
        try:
            self._formulas = load_workbook(
                self.path, data_only=False, read_only=True
            )
            self._cached = load_workbook(self.path, data_only=True, read_only=True)
        except Exception as exc:  # corrupt file, wrong format, ...
            raise WorkbookError(f"Cannot open workbook {self.path}: {exc}") from exc
        self.sheetnames = list(self._formulas.sheetnames)
        self._cache: dict[tuple[str, str], CellInfo] = {}
        self._resolving: set[tuple[str, str]] = set()

    def close(self) -> None:
        self._formulas.close()
        self._cached.close()

    def __enter__(self) -> WorkbookView:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _sheet(self, wb: Any, sheet: str) -> Any:
        if sheet not in wb.sheetnames:
            raise WorkbookError(
                f"Sheet {sheet!r} not found in {self.path.name} "
                f"(sheets: {', '.join(wb.sheetnames)})"
            )
        return wb[sheet]

    def cell(self, sheet: str, address: str) -> CellInfo:
        """Resolve one cell: literal value, or evaluated formula."""
        address = address.replace("$", "").upper()
        parse_address(address)  # validates
        key = (sheet, address)
        if key in self._cache:
            return self._cache[key]
        if key in self._resolving:
            # Formula cycle (A1 =B1, B1 =A1): unknown value, cached
            # fallback in caller; never recurse forever.
            return CellInfo(address, None, None, "#VALUE!")
        self._resolving.add(key)
        try:
            result = self._cell_uncached(sheet, address)
        finally:
            self._resolving.discard(key)
        self._cache[key] = result
        return result

    def _cell_uncached(self, sheet: str, address: str) -> CellInfo:
        ws_f = self._sheet(self._formulas, sheet)
        ws_c = self._sheet(self._cached, sheet)
        raw = ws_f[address].value
        cached = ws_c[address].value
        if isinstance(raw, str) and raw.startswith("="):
            value: Any = None
            try:
                value = evaluate_formula(
                    raw,
                    resolve=lambda ref: self.cell(sheet, ref).value,
                    resolve_range=lambda a, b: [
                        self.cell(sheet, addr).value
                        for addr in range_addresses(f"{a}:{b}")
                    ],
                )
            except (UnknownFormula, FormulaError):
                value = None
            if value is None:
                # Formula outside the evaluator's subset: trust Excel's
                # cached value; if there is none, the value is unknown.
                value = cached
            return CellInfo(address, raw, cached, value)
        return CellInfo(address, None, cached, raw)

    def iter_range(self, sheet: str, range_text: str) -> Iterator[CellInfo]:
        for address in range_addresses(range_text):
            yield self.cell(sheet, address)
