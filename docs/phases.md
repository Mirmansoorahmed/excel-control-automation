# Phases — plan before code

Aligned 12 Dec 2026 to the scratch design of record,
[`design-from-scratch.md`](design-from-scratch.md) §8 (phases
0–7, reuse/rebuild/discard). This file keeps the per-phase
detail; the scratch design wins on framing.

This project is a **fictional lab project with synthetic data**. The
phases below describe how the logic would be taken toward a real
control team step by step, and — just as important — what each phase
does **not** claim. Architecture first, then data, then workflow,
then production hardening. No phase silently assumes access to a
real bank system, a real control list, or a real workflow-tool
format.

Status key: **done** = in code and tested today · **partial** =
design exists, code incomplete · **planned** = design only.

| Phase | Theme | Status |
| --- | --- | --- |
| 0 | Scratch design & domain model | done (`design-from-scratch.md` + diagram) |
| 1 | Quantitative controls + synthetic data story | done |
| 2 | Qualitative flag-only triage, real files | done (triage + AI mock), human process planned |
| 3 | Workflow sync: TIM primary, Jira proposal | planned (state machine/outbox done, adapter not built) |
| 4 | Production hardening: scheduler, store, RBAC, retention | partial (design + performance measured) |
| 5 | Pilot / UAT & audit evidence | planned |
| 6 | Octane API adapter | planned (design only, no access claimed) |
| 7 | AI triage pilot, internal model only | partial (mock provider done, real model planned) |

---

## Phase 0 — Architecture & data model

**Goal.** One picture and one data model everyone can argue about
before more code is written: what flows in, what a finding is, who
decides what, and where the human stays in the loop.

**Inputs.** Control logic as described in general terms (quantitative
checks quarterly, qualitative checks twice a year, ~800 SE-Aufträge
per month, findings follow-up with reminders); existing code
inventory (see `architecture.md`).

**Outputs.** `docs/architecture.md` + diagram (solid = in code,
dashed = planned adapter), finding columns, YAML rule model,
document-due-date assumption written down as an assumption.

**Entry criteria.** Code inventory read; no box in the diagram
without a code module or a "planned" label.

**Exit criteria.** A reviewer can trace one SE-Auftrag from export
row to finding to re-check to closure on the diagram, and can name
every assumption (especially: documents due at closure or after
`document_due_months`, default 3).

**Tests.** Diagram boxes checked against the module inventory;
assumptions listed in one place (`architecture.md`, "Assumptions").

**Risks.** Designing for an imagined workflow-tool format.
Mitigation: generic CSV/Excel in and out; format questions are
listed as open, not guessed.

**Not claimed.** No real TIM Flow/Octane format, no real control list,
no meaning invented for internal abbreviations.

## Phase 1 — Realistic synthetic data + quantitative controls

**Goal.** Prove the quantitative logic on data that behaves like a
backlog, not like planted blocks: seasonality, workload clustering,
closure-time tail, document upload lag.

**Inputs.** Seeded generative model (`demo/generate_se_demo.py`,
parameters in `docs/demo-data.md`), `se-rules.yaml`.

**Outputs.** Demo export slice (open backlog + closures of the last
30 days, 2,356 rows from a simulated 9,820-order year), findings
Excel/JSON, edge-case file with exact boundary decoys, distribution
summary printed by the generator.

**Entry criteria.** Phase 0 data model; rules in YAML, not code.

**Exit criteria.** Independent expected-findings count from the
generator equals the tool's count; findings rate in a plausible
5–20% band; no block artefacts (no `App-Alpha`, no identical row
blocks); exact 3-month boundary tested separately.

**Tests.** Unit (age boundary, document due date, closed-complete
decoy, unknown status), integration (CSV/Excel ingest, CLI exit
codes), data-validation (sanity ranges, distinct Bearbeiter,
independent count). See `docs/testing.md`.

**Risks.** Synthetic distributions are assumptions; a real team
must replace them with its own aggregates (never raw personal data
for a lab demo). Findings rate depends on the document due-date
assumption — configurable, default documented.

**Not claimed.** The demo numbers are not a real institution's
numbers. DORA words in the demo are theme labels, not controls.

## Phase 2 — Qualitative triage (flag-only)

**Goal.** Pre-check documents for template signals so a human
reviewer starts with the suspicious ones — without pretending a
script can judge content.

**Inputs.** Document extracts (text/sections), template rules in
YAML (required sections, placeholder texts, approval section).

**Outputs.** Flagged extracts with reasons, always
"human review required". Clean extracts get no finding **and no
pass**.

**Entry criteria.** Phase 1 findings format (same columns, type
`qualitative-triage`).

**Exit criteria.** Tests prove: empty/placeholder/missing-section
documents flag; clean documents never auto-pass; an export alone
can never verify/close a qualitative finding.

**Tests.** Triage unit tests + demo extracts (10 fictional German
excerpts, 6 flagged / 4 clean at the time of writing).

**Risks.** False confidence ("the tool checked quality").
Mitigation: wording everywhere — automation marks, a human decides;
severity and report text say so.

**Not claimed.** No content judgement, no OCR/PDF parsing, no
claim that template completeness equals quality.

## Phase 3 — TIM Flow workflow integration

**Goal.** Hand findings to the workflow tool the team actually uses
for follow-up, instead of a board that is about to lose its
licences, and close the reminder loop without auto-sending mail.

**What is known.** Interview: Auffälligkeiten are uploaded into
the workflow tool, open vs. closed is visible, reminders should go
out automatically every two weeks, SharePoint licences are ending
and manual mail is the interim fallback. (Transcript rendered the
tool as "TEM"; corrected to **TIM** — TIM Flow by TIM Solutions.)
Public product pages (accessed 2026-12-11) describe BPMN 2.0
workflow design, no-code forms, automatic task assignment,
deadlines/escalations/reminders, role-based visibility, audit log,
and connectors including REST APIs and file import/export. Full
a/b/c/d separation and citations: `docs/tim-flow-integration.md`.
The team's exact TIM process, deployment and import route remain
unknown and are **not** invented here.

**Design (our side).** Generic findings export (CSV + Excel, stable
finding IDs `AFF-<SE-Auftrag>-AGE/DOCS/QUAL-…`, Bearbeiter,
Verantwortlicher, due date, status, first_seen) that a team can map
to whatever import route the team's TIM Flow process accepts; reminder-draft list
grouped by Bearbeiter with a human approval step before anything is
sent; reply handling feeds the existing re-check (`--previous`),
which verifies closed + documents complete and never blind-closes.

**Inputs.** Phase 1 findings; team's answers to the open questions
in `architecture.md` (import format, mandatory fields, file upload
or API, who sends reminders, retention).

**Outputs (planned code).** `tim-export.csv` writer + column-mapping
config, reminder-draft generator (text only, no sending), status
import back into verify mode.

**Entry criteria.** Team confirms TIM Flow import contract with a sample
file (synthetic sample is enough).

**Exit criteria.** Round-trip test: findings export → (simulated)
TIM Flow status file → verify mode closes only verified findings;
reminder drafts reviewed by a human in UAT; no mail sent by the tool.

**Tests.** Golden-file export test, round-trip verify test,
duplicate-upload idempotency test (same finding ID twice = one
board item).

**Risks.** Building against a guessed format; auto-reminders
spamming Bearbeiter. Mitigation: mapping config, human approval,
reminder cap and grouping.

**Not claimed.** No TIM Flow access, no TIM API, no automatic sending.

## Phase 4 — Production hardening

**Goal.** Run the quarterly wave unattended, repeatably and
provably, at the team's scale (~800/month, ~2,400/quarter intake,
~9,600/year) — which is small data; the hard part is governance,
not compute.

**Design.** Scheduled job or container running the CLI (no server
needed); input drop folder with checksum; run metadata (input hash,
rules version, tool version, as-of date, counts) written next to
every output; idempotent re-runs (same input + rules = same finding
IDs); dedup across quarters via finding ID + first_seen/last_seen;
structured log; alert on exit 2 (bad export) vs. exit 1 (findings);
access control on the folder holding Bearbeiter names; retention
rule for exports and findings; backup of rule files in version
control with review.

**Inputs.** Phase 3 export contract; team's scheduling/identity
environment.

**Outputs (partial today).** Performance measured (see
`testing.md`: 9,600 rows ≈ 2 s end-to-end on a laptop-class VM);
failure modes documented in `architecture.md`. Scheduler, evidence
pack and dedup store are planned code.

**Entry criteria.** Phase 3 round-trip works; data-protection owner
named (Bearbeiter names are personal data).

**Exit criteria.** Two consecutive quarterly runs produce stable IDs
and a diff report (new / still open / verified); a bad export fails
loudly with exit 2 and no partial board upload; restore-from-backup
drill done once.

**Tests.** Performance test at 800 / 9,600 / 50,000 rows, idempotency
test (run twice, identical JSON except timestamps), failure-mode
tests (duplicate IDs, unknown status, truncated CSV).

**Risks.** Personal-data leakage via findings Excel; silent rule
drift. Mitigation: minimisation (only board-needed columns),
access-controlled storage, YAML rules reviewed like code.

**Not claimed.** Not a production system today; no certification;
deployment design is a proposal for the owning team to approve.

## Phase 5 — Pilot / UAT & audit evidence

**Goal.** A human checker trusts the output enough to use it in a
real wave, and an auditor can re-perform one run later.

**Design.** Pilot on one application / one quarter with parallel
manual check on a sample; UAT script in `testing.md`; evidence pack
per run (input hash, rules file + version, tool version, command,
counts, findings, closure proof from verify mode) stored read-only;
Process Owner sign-off recorded outside the tool.

**Entry criteria.** Phase 4 run metadata; pilot scope agreed.

**Exit criteria.** Sample re-performance matches tool findings;
false-positive/false-negative log reviewed; evidence pack accepted
by the control owner for one wave.

**Tests.** UAT script executed and signed; evidence pack completeness
checklist.

**Risks.** Pilot success on easy scope generalised too fast.
Mitigation: report pilot scope and limits in the evidence pack.

**Not claimed.** No audit opinion; evidence pack supports, but does
not replace, the team's own control documentation.

## Phase 6 — Octane API adapter (future)

**Goal.** Replace the manual export with an interface pull when the
team's own interface exists, without changing rules or findings.

**Design.** Adapter interface with the same internal model as
CSV/Excel ingest (`SEAuftrag` list in, findings out); synthetic mock
for tests; credentials only via the team's secret store, never in
this repo; pagination, rate limits and partial-pull handling.

**Entry criteria.** Team provides interface documentation and a
test environment. Until then: design only.

**Exit criteria.** Mock-based contract tests; a pulled dataset and
the same dataset as CSV produce identical findings.

**Risks.** Inventing an API that does not exist. Mitigation: no
adapter code beyond the interface until documentation exists.

**Not claimed.** No Octane access, no Octane API knowledge.

---

## Order of work and decision points

1. Phase 0/1/2 are done and tested; the next decision is the
   document due-date assumption and the TIM Flow import contract
   (Phase 3 entry).
2. Phase 4 hardening only after the TIM Flow contract is known —
   otherwise the export format would be built twice.
3. Phase 5 pilot needs a named control owner; Phase 6 needs
   interface documentation. Neither is started on guesses.

## Phase 3b — Workflow sync (TIM primary, Jira alternative)

Entry: findings file + column mapping agreed with team.
Exit: one task per Auffälligkeit created idempotently in TIM Flow
(interview-evidenced) — or Jira if team chooses it instead —
14-day reminders fire, status returns into re-check verify,
re-running creates no duplicates. Tests: dedup by stable finding
ID, reminder timing, two-key closure (workflow status + fresh
export). Human approves reminder text; no auto-close.

## Phase 7 — AI triage pilot (internal model only)

Entry: labelled synthetic evaluation set, internal/approved model
(e.g. DekaGPT-class), data-protection sign-off, prompt-injection
tests. Exit: flagging precision/recall reported, human reviewers
confirm flags help, deterministic fallback tested with AI off.
No auto-pass/auto-close at any exit criterion. Design and mock
provider: `docs/ai-and-workflow.md`, `src/excel_controls/ai_triage.py`.
