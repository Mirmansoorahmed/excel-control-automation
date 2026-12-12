# Requirements — SE controls automation (end-to-end)

Spec-driven plan for the remaining phases in `docs/phases.md`.
Acceptance criteria use EARS style (WHEN … THEN the system SHALL …).
Status key: ✅ done in code · 🔶 partial/design · ⬜ planned.

## Requirement 1 — Quantitative control wave ✅

As a control-team member, I want an export checked the same way
every quarter so findings are repeatable and provable.

- WHEN an SE-Auftrag export (CSV/Excel, DE/EN headers) is ingested
  THEN the system SHALL flag orders open longer than the configured
  deadline (default 3 calendar months; exactly 3 months is due that
  day, not overdue).
- WHEN required documents are missing and due (at closure or after
  `document_due_months`) THEN the system SHALL flag the order,
  including closed orders with missing documents.
- WHEN the approver equals the assignee THEN the system SHALL flag
  a four-eyes violation.
- WHEN security/backup evidence for a critical application is
  missing or older than the configured freshness THEN the system
  SHALL flag it once per application.
- WHEN an ICT provider is named without a register entry THEN the
  system SHALL flag it once per application/provider.
- WHEN input data is broken (duplicate IDs, missing date, unknown
  status) THEN the system SHALL fail loudly or raise a data-quality
  finding — never silently skip or pass.

## Requirement 2 — Qualitative triage, flag-only ✅

- WHEN document files are provided THEN the system SHALL open them
  (.pdf/.docx/.xlsx/.txt/.md) and flag empty, missing-section,
  placeholder, or missing-approval signals as "human review required".
- WHEN a document looks clean THEN the system SHALL produce no flag
  and no pass; the human decision remains required.
- WHEN a document is scanned/encrypted/corrupt/oversized THEN the
  system SHALL flag it for human review, never pass it.

## Requirement 3 — Re-check before closing ✅

- WHEN previous findings are re-checked against a fresh export THEN
  the system SHALL mark a finding verified only if the order is
  closed AND documents are complete; otherwise it stays open with
  the reason. Qualitative findings are never verified by an export.

## Requirement 4 — Workflow sync: TIM Flow primary, Jira alternative 🔶

Interview evidence: TIM Flow. Jira is our proposal only.

- WHEN findings are exported for the workflow tool THEN the system
  SHALL write a generic CSV/Excel with stable finding IDs, assignee,
  responsible, due date, status, first_seen, plus a column-mapping
  config — no guessed TIM/Jira format hardcoded.
- WHEN the same findings are exported twice THEN the system SHALL
  produce identical IDs so re-upload creates no duplicates
  (idempotency).
- WHEN a reminder is due (14-day cycle) THEN the system SHALL draft
  reminder text grouped by assignee for human approval — it SHALL
  NOT send anything itself.
- WHEN workflow status returns THEN the system SHALL feed it into
  re-check verify (two-key closure: workflow status + fresh export).

## Requirement 5 — AI pre-check pilot (internal model only) 🔶

Mock provider exists in code; a real model is a proposal.

- WHEN AI triage runs THEN every result SHALL carry confidence, an
  evidence quote, and `human_review_required=True` (enforced in code).
- WHEN the AI is unavailable THEN the system SHALL fall back to
  deterministic triage; the control wave never depends on AI uptime.
- WHEN documents are processed THEN they SHALL stay inside the bank
  boundary (internal/approved model); no external AI API.
- WHEN the pilot is evaluated THEN flagging precision/recall on a
  labelled synthetic set SHALL be reported before any real use,
  including prompt-injection-shaped synthetic documents.

## Requirement 6 — Octane API adapter ⬜

- WHEN the team provides interface documentation and a test
  environment THEN an adapter SHALL pull orders into the same
  internal model as CSV/Excel ingest, with mock-based contract tests.
- WHEN the same dataset arrives via API and via CSV THEN findings
  SHALL be identical.
- Until then: design only, no adapter code beyond the interface,
  no claimed Octane access or format.

## Requirement 7 — Evidence pack & production hardening 🔶

- WHEN a control wave runs THEN the system SHALL record input hash,
  rules version, tool version, as-of date, and counts next to the
  outputs so an auditor can re-perform the run.
- WHEN a bad export is supplied THEN the system SHALL exit 2 with a
  clear error and no partial output treated as a result.
- WHEN two quarterly runs are compared THEN the system SHALL show
  new / still-open / verified findings with stable IDs.
