# Design — SE controls automation

Grounded in `docs/architecture.md`, `docs/phases.md`,
`docs/ai-and-workflow.md`, `docs/tim-flow-integration.md`.
Solid = in code today, dashed/planned = design only.

## Target flow

```
Octane export (today) / Octane API adapter (planned, Phase 6)
  -> Ingest + normalise (deterministic, DE/EN headers)        [code]
  -> Deterministic rules engine (quantitative)                 [code]
       age · documents · four-eyes · evidence freshness ·
       ICT third-party register · data-quality
  -> Qualitative document triage (opens real files, flag-only) [code]
  -> AI pre-check layer (provider interface + mock)            [code: mock]
       real internal model = planned pilot (Phase 7)
  -> Findings (stable IDs, Excel + JSON)                       [code]
  -> Workflow sync TIM Flow (interview) / Jira (proposal)      [planned]
       one task per Auffälligkeit, 14-day reminder draft,
       human approves, status returns
  -> Re-check verify (fresh export, never blind-close)         [code]
  -> Evidence pack (input hash, rules/tool version, counts)    [planned]
  -> Human control team decides everything that matters
```

## Components

| Component | File | Status |
| --- | --- | --- |
| Ingest + quantitative checks + verify | `src/excel_controls/se_auftraege.py` | done |
| Document opening + triage | `src/excel_controls/documents.py` | done |
| AI provider interface + mock | `src/excel_controls/ai_triage.py` | done (mock) |
| Workbook rules engine | `engine.py`, `workbook.py`, `evaluator.py` | done |
| Workflow export (generic CSV + mapping) | — | planned (Phase 3/3b) |
| Reminder draft generator | draft text exists via AI mock path | partial |
| Findings store / dedup across quarters | — | planned (Phase 4) |
| Evidence pack writer | — | planned (Phase 4/5) |
| Octane API adapter | interface design only | planned (Phase 6) |

## Data model

- Finding: stable ID (`AFF-<SE-Auftrag>-AGE/DOCS/QUAL-…`), control,
  type, SE-Auftrag, application, Bearbeiter, Verantwortlicher,
  age/due date/aging bucket, expected vs. actual, severity, status,
  first_seen.
- Rules in YAML: `se-rules.yaml` (age, documents, four-eyes,
  freshness, register), `controls-catalogue.yaml` (13 controls with
  source/frequency/automatable/owner/basis).
- Demo data: seeded generative model (~800 orders/month for a year,
  export slice 2,356 rows), findings emerge from the model;
  independent generator count must equal tool count in tests.

## Error handling & guardrails

- Exit codes 0/1/2; bad export = exit 2, no partial result.
- Duplicate IDs fail loudly; unknown status / missing date =
  data-quality finding; unreadable document = human-review flag.
- Excel formula injection neutralised; size/zip/path guards.
- AI: confidence + evidence quote, `human_review_required=True`
  enforced, prompt-injection treated as data, deterministic
  fallback, audit log (model/version/prompt/input hash/decision)
  required for a real pilot.
- Personal data (Bearbeiter names) minimised to board-needed
  columns; access-controlled storage in production design.

## Testing strategy

Unit + integration + data-validation + security + performance +
UAT script: `docs/testing.md`. Every new phase adds tests first
for its acceptance criteria in `requirements.md`, keeps the demo
counts in sync, and never weakens flag-only / never-blind-close.
