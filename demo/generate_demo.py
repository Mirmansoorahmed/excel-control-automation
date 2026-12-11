"""Generate the two demo workbooks for excel-controls.

Both workbooks describe the same fictional month-end sheet of the
fictional "RheinMain Wertpapierhaus GmbH" (Frankfurt) — synthetic data,
no real company, no real figures.

- clean.xlsx  — every control rule passes (0 findings).
- broken.xlsx — 5 planted breaks, exactly one per rule (5 findings),
  plus 2 decoys that look suspicious but are legitimate and must NOT
  be flagged (see docs/demo-data.md).

Run:  python demo/generate_demo.py
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

HERE = Path(__file__).resolve().parent
SHEET = "Monatsabschluss"
HEADERS = [
    "Position",
    "Betrag (EUR)",
    "Anzahl",
    "Stückpreis (EUR)",
    "Freigabe",
    "Kommentar",
    "Anteil am Gesamt",
]

# (Position, Betrag, Anzahl, Freigabe, Kommentar) — formulas are derived.
CLEAN_ROWS = [
    ("Depotgebühren", 1200, 12, "M. Berger", "monatlich"),
    ("Rückerstattung", 0, 5, "S. Yilmaz", ""),
    ("Transaktionskosten", 3400, 17, "A. Novak", "inkl. Börsengebühren"),
    ("Verwaltungsgebühren", 2100, 21, "M. Berger", ""),
    ("Beratungshonorar", 1500, 10, "S. Yilmaz", "Q4-Beratung"),
    ("Sonstiges", 700, 7, "A. Novak", ""),
]


def build_workbook(broken: bool = False) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    ws["A1"] = "RheinMain Wertpapierhaus GmbH — Monatsabschluss November 2026"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "FIKTIVE DATEN — Schulungs-/Demo-Arbeitsmappe, keine echten Daten"
    ws["A2"].font = Font(italic=True, size=10)
    for col, header in enumerate(HEADERS, start=1):
        cell = ws.cell(row=3, column=col, value=header)
        cell.font = Font(bold=True)

    for i, (position, betrag, anzahl, freigabe, kommentar) in enumerate(CLEAN_ROWS):
        row = 4 + i
        ws.cell(row=row, column=1, value=position)
        ws.cell(row=row, column=2, value=betrag)
        ws.cell(row=row, column=3, value=anzahl)
        ws.cell(row=row, column=4, value=f"=B{row}/C{row}")  # Stückpreis
        ws.cell(row=row, column=5, value=freigabe)
        ws.cell(row=row, column=6, value=kommentar)
        ws.cell(row=row, column=7, value=f"=B{row}/B$10")  # Anteil am Gesamt

    ws.cell(row=10, column=1, value="Gesamt")
    ws.cell(row=10, column=1).font = Font(bold=True)
    ws.cell(row=10, column=2, value="=SUM(B4:B9)")
    ws.cell(row=10, column=2).font = Font(bold=True)

    for row in range(4, 11):
        ws.cell(row=row, column=2).number_format = '#,##0.00 "EUR"'
        ws.cell(row=row, column=4).number_format = '#,##0.00 "EUR"'
        ws.cell(row=row, column=7).number_format = "0.00%"

    if broken:
        # Planted break 1 — approval missing (rule: approval-present).
        ws["E5"] = None
        # Planted break 2 — division by zero (rule: no-formula-errors).
        ws["C6"] = 0  # D6 = B6/C6 -> #DIV/0!
        # Planted break 3 — negative amount (rule: amount-in-range).
        ws["B8"] = -250
        # Planted break 4 — pasted value instead of formula
        # (rule: share-is-formula).
        ws["G8"] = 0.12
        # Planted break 5 — total skips the last row (rule: total-ties).
        ws["B10"] = "=SUM(B4:B8)"

    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 16
    ws.column_dimensions["C"].width = 10
    ws.column_dimensions["D"].width = 18
    ws.column_dimensions["E"].width = 14
    ws.column_dimensions["F"].width = 22
    ws.column_dimensions["G"].width = 16
    ws.freeze_panes = "A4"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return wb


def main() -> None:
    clean_path = HERE / "clean.xlsx"
    broken_path = HERE / "broken.xlsx"
    build_workbook(broken=False).save(clean_path)
    build_workbook(broken=True).save(broken_path)
    print(f"Wrote {clean_path}")
    print(f"Wrote {broken_path}")


if __name__ == "__main__":
    main()
