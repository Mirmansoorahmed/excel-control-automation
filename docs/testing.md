# Testing plan

How this project is tested, how a human checker would accept it
(UAT), and how to use GitHub Copilot as a second reviewer. All data
in tests and demos is synthetic.

## Test layers

| Layer | What | Where |
| --- | --- | --- |
| Unit | Each workbook rule pass/fail, formula evaluator, YAML validation, age boundary, document due date, triage flags, verify logic | `tests/test_*.py` |
| Integration | CSV/Excel ingest (German + English headers), CLI exit codes 0/1/2, findings Excel read back with openpyxl, verify round-trip | `tests/test_se_auftraege.py`, `tests/test_cli.py` |
| Data validation | Seeded demo model: independent expected count = tool count, findings rate 5–20%, ≥25 distinct Bearbeiter, no block artefacts, edge-case boundaries | `test_demo_realistic_model_counts_and_sanity`, `test_edge_cases_file_boundaries` |
| Security | Input workbook hash unchanged (read-only), formulas/macros never executed, duplicate SE-Auftrag IDs fail loudly, Excel formula-injection neutralised in output | `tests/`, `docs/security.md` |
| Performance | 800 / 9,600 / 50,000 rows end-to-end, measured below | manual script, numbers recorded here |
| UAT | Human checker script below | this document |
| CI | pytest + ruff on Python 3.10/3.12 | `.github/workflows/ci.yml` |

Run everything:

```bash
.venv/bin/python -m pytest -q        # 106 passed at time of writing
.venv/bin/ruff check src tests demo tools
```

## Performance (measured, not estimated)

Method: demo rows replicated with unique IDs to the target size
(replication biases the findings mix, so treat findings counts as
load only), then ingest + checks + findings-Excel write timed on a
laptop-class VM, Python 3.12.

| Rows | CSV size | Ingest | Checks | Excel write | Total | Peak memory |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 800 | 0.14 MB | 0.02 s | 0.03 s | 0.19 s | 0.24 s | 34 MB |
| 9,600 (≈1 year) | 1.62 MB | 0.19 s | 0.28 s | 1.68 s | 2.15 s | 74 MB |
| 50,000 | 8.43 MB | 0.95 s | 1.49 s | 9.39 s | 11.83 s | 266 MB |

Conclusion: at ~800 orders/month the quarterly wave is seconds of
compute. Excel writing dominates; if a future export were 10×
larger, write JSON/CSV first and Excel on demand. No database or
server is justified at this scale.

## UAT script (human checker, ~30 minutes)

Preconditions: fresh checkout, `.venv` installed, demo generated
(`python demo/generate_se_demo.py`).

1. **Workbook mode.** Run the clean and broken demo commands from
   the README. Expect exit 0 / PASS and exit 1 with exactly
   5 findings. Open `demo/findings-broken.md`; each finding names
   rule, severity, cell, expected vs. actual.
2. **Quantitative wave.** Run the SE-Auftrag demo command. Expect
   exit 1, 2,356 orders, 429 open Auffälligkeiten (239 age + 146 documents +
   39 four-eyes + 3 evidence freshness + 2 third-party register) at seed 20261211, as-of 2026-12-11. Open
   `demo/auffaelligkeiten.xlsx`: filter by one Bearbeiter; check
   due dates are creation + 3 calendar months; check the Summary
   and Dokumentenmatrix sheets agree with the findings sheet.
3. **Boundary.** Run against `demo/edge-cases.csv`. Expect:
   exactly-3-months order not flagged, one-day-older flagged,
   old closed complete not flagged, closed with missing documents
   flagged.
4. **Qualitative triage.** Run with `--qualitative`. Expect
   6 flagged of 10 extracts, every flag saying "human review
   required", and no document marked passed.
5. **Re-check.** Run verify mode with the same export as
   `--previous`: everything stays open with reasons. Then close
   one flagged order in a copy of the export (status
   `abgeschlossen`, all documents present) and re-run: exactly
   that finding becomes `verified`.
6. **Failure behaviour.** Point the CLI at a missing file and at a
   CSV without an ID column. Expect exit 2 and a clear error, no
   partial output file treated as a result.
7. **Read-only.** Hash the demo export before and after a run
   (`sha256sum`); hashes must match.

Sign-off records: date, checker, tool version/commit, demo seed,
counts seen, deviations. Any deviation is a defect or a documented
assumption change (see `docs/architecture.md`), never a shrug.

## GitHub Copilot as second reviewer

Copilot Student runs in the owner's VS Code; it cannot be run from
this repo's automation, and its output is a review aid, not proof.
Exact prompts to paste into Copilot Chat (with the files open):

1. Rules review — open `se-rules.yaml` and
   `src/excel_controls/se_auftraege.py`:
   > Review these control rules like an auditor. Where can an order
   > escape both the age and the document check? Is the document
   > due-date logic (closure or 3 months) consistent in code,
   > config and docs? List concrete counterexamples with dates.
2. Data-model review — open `demo/generate_se_demo.py` and
   `docs/demo-data.md`:
   > Challenge this synthetic data model. Which distributions look
   > unrealistic for a bank IT backlog, which correlations are
   > missing, and what sanity checks should the tests assert?
   > Do not suggest using real personal data.
3. Architecture review — open `docs/architecture.md` and
   `docs/phases.md`:
   > Find every place where this architecture claims something the
   > code does not do, and every planned adapter that is presented
   > as existing. Check the TIM Flow section for invented format/API
   > claims.
4. Security review — open `src/excel_controls/se_auftraege.py`:
   > Look for spreadsheet formula injection, path handling and
   > untrusted-input problems in ingest and Excel output. Give a
   > failing test case for each finding.

Record Copilot findings that are accepted as issues/tests; reject
suggestions that invent real-system formats or weaken the
flag-only qualitative rule.

## Own review pass (done for this change)

- Duplicate SE-Auftrag IDs were silently accepted (verify mode
  would keep the last row). **Fixed:** ingest now fails loudly
  listing duplicate IDs; test added.
- Findings Excel wrote untrusted text verbatim; a value starting
  with `=` would become a formula in the output workbook.
  **Fixed:** output cells are neutralised with a leading apostrophe;
  test added.
- Document findings flooded young orders (56% flagged in the first
  realistic-data run) because documents had no due date. **Fixed
  by design:** `document_due_months` assumption, documented and
  configurable; findings rate now 14.4% on the demo slice.
- Known limits kept: Excel ingest reads the first sheet only;
  JSON `generated_at` makes byte-identical re-runs differ in that
  one field (counts/IDs are stable); qualitative triage also opens real
  document files (`documents.py`); extracts remain supported.


## Development routes: Muse, Copilot, Kiro

Three build/review routes, one set of guardrails
(`.kiro/steering/product.md`): flag-only qualitative triage, human
decides, synthetic data only, no claimed real-bank formats, counts
in sync, `interview-story.md` never published.

1. **Muse** — implementation, senior architecture review, test
   and demo verification from a clean state.
2. **GitHub Copilot (VS Code)** — second reviewer; exact prompts
   above. Record accepted findings as tests; reject suggestions
   that invent real-system formats or weaken flag-only.
3. **Kiro agent** — open the project folder in Kiro. Steering files
   in `.kiro/steering/` give it persistent context; the spec in
   `.kiro/specs/se-controls-automation/` holds `requirements.md`
   (EARS acceptance criteria), `design.md`, and `tasks.md`. Approve
   requirements -> design -> tasks, run tasks one at a time, and
   after each task run `.venv/bin/python -m pytest -q` and
   `.venv/bin/ruff check src tests demo tools` and review the diff
   before continuing.

The owner also mentioned "IQ" (12 Dec 2026) alongside Copilot and
Kiro — exact name/product still to confirm, so it is not documented
as a route yet.
