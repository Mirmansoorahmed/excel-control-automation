# IDV controls and libraries — background

> Background notes for this lab project. The company in the demo data is
> fictional; the regulatory references below are real and public.

## What IDV is

**IDV = Individuelle Datenverarbeitung** (End User Computing, EUC):
applications that business users build and run themselves instead of
central IT — most often Excel workbooks (also Access, scripts). A one-off
ad-hoc analysis is not IDV; a workbook that regularly processes productive
data through formulas is. Typical examples in a bank: limit or KPI
calculations, provisions, reports used for decisions or regulatory purposes.

IDV is fast and flexible, which is why every bank has it — and risky,
because it bypasses IT's change management, access control and testing.
Typical Excel risks: faulty calculation logic, copy-paste from source
systems, manual data changes, missing plausibility checks, and no clear
separation between raw data and results.

## What the regulator expects (Germany)

- **MaRisk AT 7.2** (BaFin): the requirements for IT also apply to
  applications developed by the business units (IDV), in proportion to the
  criticality of the supported process.
- **BAIT** (BaFin, Tz. 43–44): a procedure for classifying IDV
  applications by protection needs (Schutzbedarf) and handling them
  accordingly. An IDV guideline (IDV-Richtlinie) must cover identification,
  documentation, programming guidelines, testing methodology, protection
  needs and recertification of permissions.
- **DORA**: traceable procedures for development, maintenance and release
  (Freigabe) of relevant IDV, including tests and approval before
  productive use.
- Core properties to protect: confidentiality, integrity, availability,
  authenticity (VIVA). Function separation (maker/checker), separation of
  test and production, backups.

## The control families around an IDV application

Our tool covers the *checking* part inside the workbook. Around it, a bank
runs a wider control set, in proportion to risk:

1. **Inventory (IDV-Register)** — know which IDV applications exist, who
   owns them, and how critical they are. You cannot control what you do
   not know.
2. **Classification** — rate each application by impact (customers,
   accounting, regulatory reporting, information security).
3. **Access control** — who may read, who may write; formula cells locked;
   permissions recertified regularly; files stored in controlled locations,
   not personal drives.
4. **Change control** — every change to formulas/logic is requested,
   reviewed, tested and approved (Freigabe) before productive use; version
   and change history kept.
5. **Documentation** — purpose, data sources, calculation logic and key
   assumptions written down, often as a documentation sheet inside the
   workbook itself.
6. **Input and plausibility checks** — data entering the workbook is
   validated: check totals, value ranges, reconciliation to source systems.
7. **Independent review and periodic testing** — a second person reviews
   the logic; controls are re-tested on a cycle; findings are followed up.

This project automates family 6 and part of 7: defined control criteria
(rules) checked against the workbook, with a written findings report as
evidence — the same logic a control team runs by hand, made repeatable.

## Libraries: openpyxl and pandas

- **openpyxl** reads and writes `.xlsx` files cell by cell: values,
  formulas, sheet structure, formatting. It does not calculate formulas —
  it returns the formula text and the value Excel cached at save time.
  That is exactly what control checks need: the formula itself is evidence
  (e.g. "a pasted value where a formula belongs"), and every finding needs
  a cell address.
- **pandas** is a data-analysis library: it reads Excel into a DataFrame
  (a table) for aggregation, joins and statistics. It keeps only values —
  formulas, formatting and cell addresses are lost. Under the hood, pandas
  uses openpyxl as its Excel engine.
- Rule of thumb: **checking a workbook → openpyxl; analysing its data →
  pandas.** This project checks, so it uses openpyxl (see
  `docs/decisions.md`, ADR-1). A reporting step that aggregates findings
  across many workbooks would be a natural pandas job.

## Sources

- BaFin, MaRisk AT 7.2 and BAIT (Tz. 43–44) — IDV requirements.
- FCH Gruppe, "IDV & Excel im DORA-Prüfungsfokus" — IDV governance,
  register, documentation, tests, approvals, reviews.
- Mertens, "Die Balance wahren: Elemente einer wirksamen IDV-Governance"
  — IDV definition, risks, regulatory requirements.
