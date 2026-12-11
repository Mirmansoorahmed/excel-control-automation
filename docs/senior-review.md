# Senior architecture review — 11 Dec 2026

Independent critical review of the first P0 version (commit
`c636de8`). Verdict first, evidence second. This review does not
defend the first version; findings marked **fixed** were fixed in
the same change with regression tests, the rest are roadmap.

## Verdict

The quantitative core was **directionally correct but not
production-correct**. The age rule (open > 3 calendar months,
exactly 3 months = due that day) and the never-blind-close
re-check match the interview evidence. But several silent-failure
paths would have produced false passes or false findings on a real
Octane export, and the qualitative side did not open any file at
all — it only read CSV text extracts. At DekaBank scale
(~800 SE-Aufträge/month, quarterly wave) the volume itself was
never the problem (2,347 rows run in well under a second); data
quality and silent guessing were.

## Critical / High — fixed

| # | Finding | Evidence (before) | Production impact | Fix |
|---|---|---|---|---|
| C1 | Qualitative triage never opened a document file; only CSV extracts | `se_auftraege.load_document_extracts` was the only qualitative input | The twice-yearly qualitative control opens real documents; the tool could not do the job it claimed to pre-check | New `documents.py`: opens .pdf (pypdf), .docx (zip+xml, no macros), .xlsx (openpyxl read-only), .txt/.md; `--qualitative-files manifest.csv` and `--qualitative-dir DIR`; scanned/encrypted/corrupt/unsupported/oversized files become human-review flags, never passes |
| C2 | Missing creation date silently skipped age + document checks | `run_se_checks`: `if order.created and ...`, `documents_due` false when open + no date | False pass: an order with no date was invisible to both controls | `data-quality` finding (unknown status, missing/future creation date); order is flagged, not guessed |
| C3 | Unknown status silently treated as open | `is_closed` false for anything unknown | False age findings for e.g. storniert/abgebrochen; board noise, Bearbeiter distrust | Status classification open/closed/cancelled/unknown; unknown → data-quality finding; cancelled = terminal (documented assumption, confirm status names with team) |
| C4 | Previously verified finding stayed verified even if order reopened | `verify_findings` short-circuited `status == "verified"` | Stale evidence: reopened order still shown closed in audit evidence | Verified findings are re-checked against every fresh export |
| C5 | CSV delimiter sniffing fragile; quoted newlines corrupted | `csv.Sniffer` on first 4,096 chars failed on the demo export itself; `text.splitlines()` broke quoted multiline fields | Real German exports (semicolon, document lists with semicolons in quotes, cp1252 umlauts) could fail or misparse silently | Deterministic header-line delimiter detection, `io.StringIO` parsing, utf-8-sig with cp1252 fallback |
| C6 | Document matching required exact type name | `missing_documents` exact normalised match | Real file names (`Architektur_SE-123_v2.pdf`, `Sicherheitskonzept.docx`) would all count as missing → flood of false findings | Required type matched inside uploaded name (normalised containment) |
| H1 | Formula cycle recursed forever / returned 0 | `WorkbookView.cell` recursive resolve, no cycle guard; evaluator treats None as 0 | A cyclic workbook hangs or silently totals 0 | Cycle detection + memoisation; cycle → `#VALUE!` error value |
| H2 | No size/zip-bomb guards on exports/workbooks | `load_export`, `WorkbookView` opened any size | One hostile/corrupt file can OOM the quarterly run | 50 MiB file limit, zip entry/uncompressed limits, range cap 100,000 cells, document limit 25 MiB |
| H3 | Malformed previous-findings JSON crashed with traceback | `load_previous_findings` passed dict straight into dataclass | Verify mode dies instead of exit 2 with a clear error | Schema validation (required keys, type/status enums) → `SEError` |
| H4 | Duplicate canonical headers silently first-wins | `field_by_col.setdefault` | Two status/date columns → wrong column checked, no warning | Duplicate canonical column → loud error |
| H5 | Formula-injection guard bypassable with leading tab/space | `_excel_safe` checked first character only | Findings Excel could carry a live formula from untrusted export text | Leading whitespace/control stripped before check, `\|` included |

## Medium — partly fixed, rest roadmap

- **Findings identity:** IDs are stable (`AFF-<se>-AGE/DOCS/QUAL-…`)
  and output is now sorted by ID for stable diffs. `first_seen`
  is still keyed by SE-Auftrag, not by finding — across quarters a
  new finding type on an old order inherits the old date. Roadmap:
  first_seen per finding ID, dedup/status history (Phase 4).
- **Partial bad rows:** one unparseable date fails the whole run
  (exit 2). Deliberate for a control (no silent partial evidence),
  but production should quarantine bad rows into data-quality
  findings and still report the rest. Roadmap.
- **Memory:** orders + findings + matrix all in memory; 50,000
  rows measured 266 MB in the earlier performance run. Fine at
  800/month, not a streaming design. Roadmap if volume grows 10×.
- **Date parsing:** `%d/%m/%Y` is ambiguous with US exports;
  timezone offsets are ignored (date-only control, documented).
  Confirm Octane export date format with the team.
- **Config:** duplicate/empty required documents/sections and
  empty approval section now fail validation (fixed). Status name
  sets and document-due timing remain assumptions (below).
- **TIM Flow:** adapter is design-only, generic export. Correct
  claim level; do not present as integration. Open questions in
  `docs/tim-flow-integration.md`.
- **Demo data:** realistic model, but parameters (lognormal
  median, missing-doc probabilities, document-due 3 months) are
  invented. Findings rate 14.4% is a model output, not evidence
  about DekaBank. Stated in `docs/demo-data.md`; keep stating it.
- **Tests:** several tests mirrored implementation counts; the
  demo test now also asserts sanity ranges and independent
  generator/tool count agreement. New regression tests cover
  C2–C6, H1, H3 and document opening (79 tests total).

## Low

- JSON `generated_at` makes byte-identical reruns impossible;
  findings themselves are deterministic. Acceptable, documented.
- Bool values count as numbers in totals (Python `bool` is `int`);
  range rule already excludes bool. Minor, roadmap.
- Excel export reads first sheet only; sheet selection is a
  team-confirmation item, not a guess to bake in.

## Assumptions that must be confirmed with the team

1. Exact status names in Octane (open/closed/cancelled variants).
2. Document list per change type and when documents are due
   (at closure? after 3 months? immediately?) — currently
   `document_due_months: 3`, configurable.
3. Template sections per document type for qualitative triage.
4. Export format/columns and creation-date field that starts the
   3-month clock.
5. TIM Flow import format/fields and who configures the workflow.
6. What ISM stands for and which DORA/EZB/ISM clauses map to
   which controls (see `docs/se-prozess-and-octane.md`).

## What was already right

Read-only inputs, macros/formulas never executed, YAML rules with
loud unknown-key failure, duplicate SE-Auftrag IDs refused,
never-blind-close, qualitative flag-only with no auto-pass,
synthetic-data honesty, exit codes 0/1/2. Those stay.
