# Excel Control Check — broken.xlsx

Checked broken.xlsx against 5 control rule(s) from `rules.yaml` on 2026-12-10 06:31 UTC.

## Summary

- **Findings: 5** (critical: 1, high: 3, medium: 1, low: 0)
- Result: **FAIL — findings need follow-up**

## Findings

### 🔴 CRITICAL — no-formula-errors (`Monatsabschluss!D6`)

- **Rule:** no-formula-errors (no_error)
- **Finding:** Cell D6 contains the Excel error '#DIV/0!'.
- **Befund (DE):** Die Zelle D6 enthält den Excel-Fehler '#DIV/0!'.
- **Expected:** a valid value
- **Actual:** #DIV/0!

### 🟠 HIGH — amount-in-range (`Monatsabschluss!B8`)

- **Rule:** amount-in-range (range_bound)
- **Finding:** Value -250 in B8 is outside the allowed range [0, 50000].
- **Befund (DE):** Der Wert -250 in B8 liegt außerhalb des zulässigen Bereichs [0, 50000].
- **Expected:** [0, 50000]
- **Actual:** -250

### 🟠 HIGH — approval-present (`Monatsabschluss!E5`)

- **Rule:** approval-present (approval_present)
- **Finding:** Approval (Freigabe) missing in E5 — four-eyes principle not documented.
- **Befund (DE):** Freigabe fehlt in E5 — Vier-Augen-Prinzip nicht dokumentiert.
- **Expected:** a name (approver)
- **Actual:** —

### 🟠 HIGH — total-ties (`Monatsabschluss!B10`)

- **Rule:** total-ties (totals_tie)
- **Finding:** Total 6450 does not equal the sum of B4:B9 (7150); difference -700.
- **Befund (DE):** Die Summe 6450 stimmt nicht mit der Summe von B4:B9 überein (7150); Differenz -700.
- **Expected:** 7150
- **Actual:** 6450

### 🟡 MEDIUM — share-is-formula (`Monatsabschluss!G8`)

- **Rule:** share-is-formula (no_hardcode)
- **Finding:** Cell G8 holds a pasted value (0.12) where a formula is expected — the check can silently become stale.
- **Befund (DE):** Die Zelle G8 enthält einen eingetippten Wert (0.12), wo eine Formel erwartet wird — die Prüfung kann unbemerkt veralten.
- **Expected:** a formula
- **Actual:** 0.12
