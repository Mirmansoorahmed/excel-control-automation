# End-to-end automation: rules + AI + workflow (TIM / Jira)

User direction 11 Dec 2026: not only a Python script — use AI as
much as sensibly possible, end-to-end automation, Jira can be used
too. Honesty split: **interview evidence** is TIM Flow + existing
Python script + DekaGPT mentioned, and she was *sceptical* about
automating qualitative judgement ("da muss einfach ein Mensch
reinschauen", 00:25:19). **AI layer and Jira are our proposal**,
framed as vorprüfen/markieren (pre-check/flag) only.

## Target architecture (production shape)

```
Octane export / API (planned)
  -> Scheduler / event trigger
  -> Ingest + normalise (deterministic)
  -> Deterministic rules engine (quantitative: age, documents,
     four-eyes, evidence freshness, third-party register)
  -> AI triage layer (qualitative pre-check, flag-only)
  -> Findings store (stable IDs, dedup across quarters)
  -> Workflow sync: TIM Flow (interview) OR Jira (proposal)
       one task/issue per Auffälligkeit, assignee=Bearbeiter,
       deadline + 14-day reminder, escalation
  -> Bearbeiter reply / fix in Octane
  -> Re-check verify (fresh export; never blind-close)
  -> Evidence pack (input hash, rules version, AI audit log)
  -> Human control team decides everything that matters
```

What stays human: qualitative judgement, closing a finding,
sending reminders, accepting risk, talking to Bearbeiter,
deciding which controls to automate.

## AI layer — where it helps, where it must not

Helps (pre-check/draft): section completeness, template deviation,
placeholder/empty detection, document-type classification,
extracting approval/evidence dates, summarising an Auffälligkeit,
drafting reminder/reply text for human approval.

Must not: auto-pass a document, auto-close a finding, judge
whether architecture/security content is *correct*, send email,
change Octane/TIM/Jira state without human-approved workflow rule.

Code today: `src/excel_controls/ai_triage.py` — provider
interface, deterministic mock provider (keyword/section, no
network/keys), result schema with confidence + evidence quote +
`human_review_required=True` enforced in code (constructing a
result with False raises). CLI: `--qualitative extracts.csv
--ai-triage mock`. A real provider plugs in behind the same
interface and must run **inside the bank** (internal/approved
model such as the DekaGPT she mentioned). Bank documents must
never go to an external AI API.

Guardrails for a bank:

- Human decision always; AI flag includes evidence quote/page and
  confidence so verification takes seconds.
- Data protection: documents stay inside bank boundary; external
  AI provider would be an ICT third party under DORA Art. 28–30
  (register, contract, exit) — another reason internal model first.
- Prompt injection: document text is data, never instructions;
  provider prompt must ignore instructions inside documents, and
  tests must include injection-shaped synthetic documents.
- Evaluation: labelled synthetic set (flag / no-flag) measuring
  precision/recall of *flagging* before any pilot; threshold tuned
  for recall (miss nothing) because human reviews flags.
- Fallback: AI unavailable → deterministic triage still runs;
  control wave never depends on AI uptime.
- Audit log: model, version, prompt template version, input hash,
  result, human decision — per flag, for EZB/audit re-performance.

## Workflow layer — TIM Flow vs Jira

TIM Flow is the interview-evidenced path (see
`tim-flow-integration.md`): upload Auffälligkeiten, open/closed,
automatic reminders. That is the primary design.

Jira is our alternative/complement proposal only — she did not
mention Jira for this. Public Atlassian facts (accessed
2026-12-11): Jira Cloud REST API can create/edit issues
(POST /rest/api/3/issue) —
https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/
Automation rules exist with service limits —
https://confluence.atlassian.com/automation/automation-service-limits-993924705.html
Design if Jira were chosen: one issue per Auffälligkeit with
stable external ID label for dedup, assignee Bearbeiter, due date,
automation rule for 14-day reminder/escalation, status webhook or
polling back into re-check verify, closure only after fresh-export
verification (two-key closure, same as TIM design). Running both
TIM and Jira for the same findings would double-book work; pick
one workflow home. Recommendation: TIM first because team already
has commitment; Jira only if TIM import/API proves impossible.

## Phases added

- **Phase 3b Workflow sync (TIM primary, Jira alternative):**
  entry = findings file + mapping agreed; exit = tasks created
  idempotently, reminders fire, status returns, no duplicates on
  re-run. Tests: dedup, reminder timing, two-key closure.
- **Phase 7 AI triage pilot:** entry = labelled synthetic eval set
  + internal model approval + data-protection sign-off; exit =
  precision/recall reported, human reviewers confirm flags are
  useful, fallback tested. No auto-pass at any exit criterion.
