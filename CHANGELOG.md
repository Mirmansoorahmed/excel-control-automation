# Changelog

## Tools-communication chart + name suggestions — 2026-12-12

- Owner correction: "Excel Control Automation" is the wrong
  name — it sounds like a file/formula tool; this is a
  compliance control. `docs/tools-communication.md`: ten name
  options (German/English, meaning, pros/cons, repo slug, CLI),
  recommendation SE-Prozess Compliance Control
  (`se-prozess-compliance-control`, CLI `se-control`), fallback
  Auffälligkeit Loop, rename plan (GitHub redirect, package/CLI
  rename with alias, link updates incl. thank-you email).
  Nothing renamed — owner chooses first.
- Separate chart `docs/tools-communication.svg` (+ PNG,
  generator `tools/make_tools_communication_diagram.py`):
  tools as nodes with generic icons, arrows labelled with what
  passes and in which format (SE-Auftrag list CSV/Excel today,
  REST planned; Auffälligkeit; 1 TIM task/finding planned;
  reminder human-approved; reply tracked; fresh-data re-check;
  document text inside bank; AI flag + evidence, never pass;
  human decision; evidence pack), how it catches (missing
  document, age >3 months, four-eyes; empty/template-mismatch
  flag-only), rules strip on top, no Kiro/workbook box.
  Rendered and visually verified full-size + crop.
- README + design-from-scratch link the chart and mark the
  name pending owner choice. No code/count change: 106 tests,
  demo 429/434/443.

## Rules layer, tools, rulebook matching, Octane API — 2026-12-12

- Owner correction: rules must be visible first. Diagram
  regenerated from scratch with a green rules layer on top
  (DORA + EZB/ECB + ISM + internal -> SE-Prozess rulebook
  ~88 pages versioned -> control catalogue YAML -> quantitative
  rules + qualitative template), generic tool icons per step
  (book/database/funnel/check/list/bell/envelope/document/
  person/archive/warning, no vendor logos), tool names in step
  labels (Octane, Python rules, Excel/JSON, SharePoint ->
  Outlook -> TIM, email, PDF/Word + DekaGPT/AI flag-only).
  Rendered and visually verified full-size + crops.
- `docs/design-from-scratch.md` new §0: which rules are which
  (DORA = EU law; EZB/ECB = Central Bank supervision and
  evidence requests, ECB cloud guide = supervisory expectation
  not new law; EBA != ECB; ISM unexplained), five basic control
  examples end to end (documents before closure, 3-month
  closure, four-eyes, template completeness, evidence
  freshness/register; interview vs regulation basis labelled),
  automating quantitative (deterministic) + qualitative
  (AI flag-only) in one findings loop, her tools first table
  (Octane, Python script, Excel, SharePoint ending -> Outlook
  Q1 -> TIM, DekaGPT, Teams/Planner; Jira proposal-only),
  88-page rulebook matching design (we do not have it;
  obligations -> catalogue -> YAML/template -> findings cite
  rulebook version/section; fictional-clause worked example),
  Octane API data path (public REST/paging/auth facts cited,
  DekaBank unknowns listed, export/API share one ingest).
- Kiro/Copilot clarified everywhere as build tools only, not
  system components (README, design §0.4/§9, diagram footer).
- No code/count change: 106 tests, demo 429/434/443.

## Scratch design + plan — 2026-12-12

- `docs/design-from-scratch.md`: complete compliance-first design
  of record — problem, principles, actors, domain model, control
  catalogue, system architecture, 100-Auftrag data-flow loop and
  state machine, phases 0–7 with entry/exit criteria, testing
  strategy, production plan, open questions for the team.
  Interview evidence / DORA-EZB research / proposal kept apart;
  she gave no concrete DORA example.
- `docs/design-architecture.svg/.png` (+ generator
  `tools/make_design_diagram.py`): scratch architecture diagram,
  compliance flow only, no workbook/formula box; rendered and
  visually verified, no overlap/clipping.
- README leads with the scratch design; `docs/phases.md` and
  `.kiro` spec tasks aligned to phases 0–7 (done vs planned
  honest). Workbook formula checker stays secondary/legacy,
  outside the main design. No code/count change: 106 tests,
  demo 429/434/443.

## Transcript audit + framing correction — 2026-12-12

- `docs/transcript-audit.md`: full timestamped audit. She described
  SE-Prozess compliance control (Fachbereiche build/maintain,
  ~800 SE-Aufträge/month, DORA/EZB/ISM/internal, quantitative
  4x/year, qualitative 2x/year, Auffälligkeit loop). She gave no
  concrete DORA example (incident reporting was Mir's example) and
  never mentioned formulas/workbook totals.
- README, architecture diagram/docs, data-flow and interview story
  now lead with compliance control; workbook formula checker demoted
  to secondary/legacy module from posting Excel/IDV context.
- No code/count change: implementation already matched the audit.


## End-to-end data-flow loop — 2026-12-12

- `docs/data-flow.md` + diagram (`docs/data-flow.svg/.png`): full
  loop quantitative -> finding -> task/email -> reply tracking ->
  re-check -> qualitative vs. rulebook -> human decision ->
  verified close, with 100-Auftrag worked example.
- `workflow.py`: state machine with guards (no close without human
  accept + verified re-check, no qualitative before quantitative
  pass without recorded override), outbox email/reply records
  (never sends), 14-day reminder timer, reminder/loop escalation,
  idempotent ingest, evidence pack with SHA-256, deterministic
  100-Auftrag simulation. CLI: `control-check workflow-demo`.
- Rulebook/template version (`qualitative.rulebook_version` in
  `se-rules.yaml`) recorded on every finding and evidence pack;
  workflow timers/limits under `workflow:` in the same YAML.
- Kiro steering/spec files (`.kiro/`) and fixed architecture
  diagram labels. 106 tests total.

## Senior review + document opening — 2026-12-11

- Independent senior review (`docs/senior-review.md`): verdict,
  Critical/High findings fixed with regression tests.
- Real document checker (`documents.py`): opens .pdf/.docx/.xlsx/
  .txt/.md, flag-only triage, scanned/encrypted/corrupt/oversized
  flagged for human review, never auto-pass. CLI
  `--qualitative-files` / `--qualitative-dir`; synthetic demo
  documents via `demo/generate_demo_documents.py` (5 of 10 flagged).
- Data-quality findings for unknown status / missing or future
  creation date; cancelled = terminal; verified findings are
  re-checked; deterministic CSV delimiter detection; cp1252
  fallback; document file-name matching; formula-cycle guard;
  size/zip-bomb guards.
- `docs/se-prozess-and-octane.md`: interview evidence vs public
  Octane facts vs assumptions to confirm.
- 79 tests total.


All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/);
versioning follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- `control-check se-auftraege`: quantitative SE-Auftrag control over
  a CSV/Excel export (read-only, tolerant German/English headers) —
  age > configured months and missing required documents become
  Auffälligkeiten with Bearbeiter/Verantwortlicher/age/due date/
  aging bucket, written as an Excel workbook (findings + summary +
  document matrix) and JSON. Rules in `se-rules.yaml`.
- Re-check before closing (`--previous`): a finding is verified
  only when a fresh export shows the order closed and documents
  complete; otherwise it stays open with the reason.
- Qualitative triage (`--qualitative`): flag-only template
  pre-check (empty, missing sections, placeholder, missing approval
  section) — always "human review required", never auto-pass.
- Synthetic SE-Auftrag demo (`demo/generate_se_demo.py`): seeded
  population model (~800/month for a year, seasonality, workload
  clustering, document upload lag), export slice 2,347 rows,
  360 findings emerging from the model; boundary decoys in
  `demo/edge-cases.csv`.
- Phases plan (`docs/phases.md`), reworked architecture with
  diagram (`docs/architecture.md/.png/.svg`), testing plan with
  measured performance and UAT script (`docs/testing.md`).
- Document due-date rule (`document_due_months`, default 3):
  missing documents flag at closure or after the due date.
- Guards: duplicate SE-Auftrag IDs fail loudly; findings Excel
  neutralises formula injection. 65 tests total.

## [0.1.0] — 2026-12-11

### Added
- `control-check` CLI: checks an Excel workbook against declarative
  control rules in YAML, read-only, with Markdown + JSON findings reports
  and CI-friendly exit codes (0 = pass, 1 = findings, 2 = input error).
- Six rule types: `totals_tie`, `no_error`, `range_bound`,
  `approval_present`, `no_hardcode`, `completeness`.
- Minimal, safe formula evaluator (SUM/AVERAGE/COUNT, arithmetic);
  formulas are treated as data and never executed; macros never run.
- Strict rule validation: a malformed rule fails loudly before any check
  runs — a control is never silently skipped.
- Demo workbooks (clean + broken) with planted breaks and decoys,
  generated by `demo/generate_demo.py`. Fictional company, synthetic data.
- Documentation: architecture, control catalog, design decisions (ADRs),
  security threat model, IDV background.
- CI workflow (pytest + ruff, Python 3.10/3.12).
