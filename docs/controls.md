# Control catalog

All five demo rules live in `rules.yaml` and run against the sheet
`Monatsabschluss` of the demo workbooks. Each rule has an id, a type, a
severity, and a description in English and German.

## total-ties — "Stimmt die Summe?" (severity: high)

**Rule id:** `total-ties`
**What it checks:** the total cell `B10` equals the sum of the amounts
`B4:B9`, within a tolerance of 0.01 (rounding).
**Why it matters:** a total that does not tie means a row was missed, a
value was changed after the total was written, or the formula covers
the wrong range. In the demo the broken workbook's total uses
`=SUM(B4:B8)` — it silently skips the last row, so the total is 6,450
while the real sum is 7,150 (difference −700).
**Demo example:** `B10`, expected 7,150, actual 6,450.
**Severity reasoning:** high, not critical — a wrong total is a real
error, but it is visible and provable; it does not by itself mean data
was lost.

## no-formula-errors — "Keine Fehlerwerte" (severity: critical)

**Rule id:** `no-formula-errors`
**What it checks:** no cell in `D4:D9` (Stückpreis) contains an Excel
error value such as `#DIV/0!`, `#REF!`, `#VALUE!`.
**Why it matters:** an error value means the calculation behind the
cell broke — and every downstream cell that uses it breaks too. It is
the one finding that says "this sheet cannot be trusted at all until
this is fixed".
**Demo example:** `D6` — the formula is `=B6/C6` and `C6` (Anzahl) is
0, so the result is `#DIV/0!`.
**Severity reasoning:** critical — a broken calculation poisons every
number that depends on it.

## amount-in-range — "Beträge im zulässigen Bereich" (severity: high)

**Rule id:** `amount-in-range`
**What it checks:** every amount in `B4:B9` is between 0 and 50,000 EUR.
**Why it matters:** a negative amount (or an absurdly large one) is
almost always a data-entry error or a sign error — e.g. a refund typed
as a charge, or a misplaced decimal. The range is a business rule: it
comes from the control owner, not from the tool.
**Demo example:** `B8` = −250 (Beratungshonorar). Boundaries pass:
0.00 (a genuine zero, see decoys) and 50,000 are allowed.
**Severity reasoning:** high — a wrong amount flows straight into the
total and into every report built on it.

## approval-present — "Freigabe vorhanden?" (severity: high)

**Rule id:** `approval-present`
**What it checks:** every row in `E4:E9` (Freigabe) has a name — the
four-eyes principle (Vier-Augen-Prinzip) documented in the sheet.
**Why it matters:** a missing approval means nobody confirmed the row.
Without the name there is no accountability: if the row is wrong, no
one can say who checked it.
**Demo example:** `E5` is empty (Rückerstattung) — the row was entered
but never approved.
**Severity reasoning:** high — not a calculation error, but a missing
control step. In a real team this is the finding that goes back to the
responsible person for follow-up.

## share-is-formula — "Anteil ist eine Formel, kein Wert" (severity: medium)

**Rule id:** `share-is-formula`
**What it checks:** every cell in `G4:G9` (Anteil am Gesamt) contains
a formula, not a pasted literal value.
**Why it matters:** a pasted value looks right today and is wrong
tomorrow — when the amounts change, the share does not update. It is
the classic silent-stale-check: the sheet *looks* controlled, but the
check stopped working the day someone pasted over the formula.
**Demo example:** `G8` holds the literal `0.12` instead of
`=B8/B$10`.
**Severity reasoning:** medium — nothing is numerically wrong *yet*;
the risk is that it becomes wrong without anyone noticing.

## required-fields — "Pflichtfelder gefüllt?" (severity: high)

- **Type:** `completeness`
- **Checks:** every cell in a required range holds a value — no gaps.
- **Why:** a missing account number, cost centre or reference breaks
  downstream processing and reconciliation; gaps are easy to overlook
  by eye in a long sheet.
- **Example finding:** required value missing in `A5` — completeness
  check failed.

## Adding a new control

Add an entry to `rules.yaml`:

```yaml
- id: my-new-control
  type: range_bound
  severity: medium
  description: "What it checks, in one sentence."
  description_de: "Was die Kontrolle prüft, in einem Satz."
  sheet: Monatsabschluss
  range: B4:B9
  min: 0
  max: 100000
```

No code change needed. If you need a new rule *type*, see
`docs/architecture.md` ("What happens when a new rule is added?").


## SE-Auftrag controls — quantitative + qualitative triage

Configured in `se-rules.yaml`, implemented in
`src/excel_controls/se_auftraege.py`, run with
`control-check se-auftraege export.csv se-rules.yaml`.
Synthetic demo data only; no real control list, no Octane connection.

### se-age — "Offen nach drei Monaten?" (quantitative, severity: high)

**Checks:** an SE-Auftrag that is not closed and whose due date
(created + `age_gt_months` calendar months, default 3) is before the
control date. Exactly 3 months old is due that day — not flagged.
**Why:** every order has a fixed window to finish; past it, someone
must follow up with the Bearbeiter. Age, due date and aging bucket
(0-1 / 1-3 / 3-6 / 6-12 / >12 months) go on the finding.
**Decoy:** old but closed + complete — not flagged.

### se-documents — "Alle Dokumente hochgeladen?" (quantitative, high)

**Checks:** every document in `required_documents` is present
(list column or per-document column). Missing documents are listed
in the finding and in the Dokumentenmatrix sheet.
**Decision:** closed orders with missing documents are still
flagged. Closing must not hide a document gap, and the re-check
below requires closed *and* complete.

### se-recheck — "Nicht blind abschließen" (closure check)

**Checks:** previous Auffälligkeiten against a fresh export.
`verified` only when the fresh export shows the order closed and
its documents complete; otherwise the finding stays `open` with the
reason (not in export / still open / documents still missing).

### qualitative-triage — "Mensch entscheidet" (flag-only, medium)

**Checks:** document extracts for template signals only — empty
text, missing required sections/headings, placeholder text,
missing approval section. Result is always "human review
required", even when no flag fires. **Never** an auto-pass, never a
content judgement: quantitative presence can be automated,
qualitative quality is decided by a human who opens the document.
